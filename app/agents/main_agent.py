from __future__ import annotations
import json
import logging
import re
from datetime import datetime
from dataclasses import dataclass
from typing import Any, Dict, Optional
from app.agents.sql_agent import SQLAgentResult, sql_agent
from app.agents.web_search_agent import SearchToolResult,web_search_tool
from app.core.config import settings
from app.infrastructure.llm_client import openai_client
from app.observability.llm_observer import observe_llm_call
from app.memory.conversation import conversation_buffer
from app.memory.business_context import business_context_manager
from app.memory.user_profile import UserProfile, user_profile_store
from app.tools.context_tools import context_tools
from app.tools.viz_tool import viz_tool
from app.planning.visualization_policy import VisualizationPolicy, visualization_policy
from app.agents.llm_query_analyzer import QueryAnalysisResult, query_analyzer




from app.prompts.main_prompt import (
    MAIN_SYSTEM_PROMPT,
    MAIN_ERROR_PROMPT,
)

from app.prompts.router_prompt import (
    ROUTER_SYSTEM_PROMPT,
    ROUTER_USER_PROMPT,
    ROUTER_FEW_SHOT_EXAMPLES
)   

from app.prompts.response_prompt import (
    RESPONSE_SYSTEM_PROMPT,
    RESPONSE_USER_PROMPT,
    RESPONSE_ERROR_PROMPT,
)

logger = logging.getLogger(__name__)

_SLASH_DATE_PATTERN = re.compile(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b")

def _normalize_dates_in_text(text: str) -> str:
    def replace(match):
        day, month, year = match.groups()
        try:
            dt = datetime(int(year), int(month), int(day))
            return dt.strftime("%Y-%m-%d")
        except ValueError:
            return match.group(0)
    return _SLASH_DATE_PATTERN.sub(replace, text)

@dataclass
class MainAgentResult:
    answer: str

    error: Optional[str] = None

    sql: str = ""

    chart_path: Optional[str] = None

    web_search_result: Optional[SearchToolResult] = None
    
    from_cache: bool = False

    def to_dict(self) -> Dict[str, Any]:
        web_result = None

        if self.web_search_result:
            web_result = {
                "summary": self.web_search_result.summary,
                "sources": self.web_search_result.sources,
                "confidence": self.web_search_result.confidence,
            }

        return {
            "answer": self.answer,
            "sql": self.sql,
            "chart_path": self.chart_path,
            "web_search_result": web_result,
            "error": self.error,
            "from_cache": self.from_cache,
        }






class MainAgent:


    def __init__(self) -> None:
        self._sql_agent = sql_agent
        self._web_search_tool = web_search_tool
        self._viz_tool = viz_tool
        self._context_tools = context_tools
        self._query_analyzer = query_analyzer
        self._visualization_policy = visualization_policy
        self._business_context_manager = business_context_manager

    def process(
        self,
        question: str,
        session_id: str = "default",
        user_id: str = "anonymous",
        generate_chart: bool = False,
    ) -> MainAgentResult:
    
        question = _normalize_dates_in_text(question)
        question = self._business_context_manager.resolve(session_id, question)

        try:
            conversation_buffer.add_turn(session_id, "user", question)

            profile = user_profile_store.get_profile(user_id)

            tool_name = self._select_tool(question, session_id)

            analysis = None
            if tool_name in ("sql", "visualization"):
                analysis = self._query_analyzer.analyze(question)
                if analysis.requires_clarification:
                    result = MainAgentResult(
                        answer=analysis.clarification_question or ""
                    )
                    conversation_buffer.add_turn(
                        session_id,
                        "assistant",
                        result.answer,
                    )
                    return result
                question = analysis.rewritten_query
                self._business_context_manager.update(session_id, analysis, question)

            if tool_name == "sql":
                result = self._handle_sql_query(
                    question,
                    user_id,
                    profile,
                    generate_chart,
                    intent=analysis.intent if analysis else "",
                )

            elif tool_name == "web_search":
                result = self._handle_web_search(
                    question,
                )

            elif tool_name == "context":
                result = self._handle_context(
                    question,
                    profile,
                )

            elif tool_name == "visualization":
                result = self._handle_chart_request(
                    question,
                    user_id,
                    profile,
                    intent=analysis.intent if analysis else "",
                )

            else:
                result = self._handle_direct_answer(
                    question,
                    session_id,
                )

            conversation_buffer.add_turn(
                session_id,
                "assistant",
                result.answer,
            )

            return result

        except Exception as e:
            logger.error("Main agent error: %s", e, exc_info=True)

            result = MainAgentResult(
                answer="I encountered an error processing your request. Please try again.",
                error=str(e),
            )

            conversation_buffer.add_turn(
                session_id,
                "assistant",
                result.answer,
            )

            return result
        
    

    def _select_tool(self, question: str, session_id: str) -> str:
        history = conversation_buffer.format_history(session_id)

        messages = [
            {
                "role": "system",
                "content": ROUTER_SYSTEM_PROMPT + "\n\n" + ROUTER_FEW_SHOT_EXAMPLES,
            },
            {
                "role": "user",
                "content": ROUTER_USER_PROMPT.format(
                    query=question,
                    history=history,
                ),
            },
        ]
        try:
            response = observe_llm_call(
                operation="select_tool",
                model=settings.openai_model,
                prompt=messages,
                callable=lambda: openai_client.chat(messages, temperature=0.0, max_tokens=256),
            )
            response = response.strip()
            if response.startswith("```"):
                response = re.sub(r"^```(?:json)?\s*", "", response)
                response = re.sub(r"\s*```$", "", response)
            data = json.loads(response)
            allowed_tools = {
                "sql",
                "web_search",
                "context",
                "visualization",
                "chat",
            }

            tool = data.get("tool", "chat")

            if tool not in allowed_tools:
                logger.warning("Invalid tool selected: %s", tool)
                tool = "chat"

            logger.info("Selected tool: %s", tool)

            return tool
        
        except Exception as e:
            logger.warning("Tool selection failed: %s, defaulting to chat", e)
            return "chat"
        

    def _generate_response(
        self,
        *,
        question: str,
        tool: str,
        tool_output: str,
        max_tokens: int = 500,
    ) -> str:
        """
        Generate a natural language response from a tool output.
        """

        messages = [
            {
                "role": "system",
                "content": RESPONSE_SYSTEM_PROMPT,
            },
            {
                "role": "user",
                "content": RESPONSE_USER_PROMPT.format(
                    question=question,
                    tool=tool,
                    tool_output=tool_output,
                ),
            },
        ]

        return observe_llm_call(
            operation="generate_response",
            model=settings.openai_model,
            prompt=messages,
            callable=lambda: openai_client.chat(
                messages=messages,
                temperature=0.0,
                max_tokens=max_tokens,
            ),
        )
    

    def _generate_error_response(
        self,
        *,
        error: str,
        max_tokens: int = 200,
    ) -> str:
        """
        Generate a user-friendly error response.
        """

        messages = [
            {
                "role": "system",
                "content": RESPONSE_SYSTEM_PROMPT,
            },
            {
                "role": "user",
                "content": RESPONSE_ERROR_PROMPT.format(
                    error=error,
                ),
            },
        ]

        return observe_llm_call(
            operation="generate_error_response",
            model=settings.openai_model,
            prompt=messages,
            callable=lambda: openai_client.chat(
                messages=messages,
                temperature=0.0,
                max_tokens=max_tokens,
            ),
        )
    
    def _handle_sql_query(
        self,
        question: str,
        user_id: str,
        profile: UserProfile,
        generate_chart: bool,
        intent: str = "",
    ) -> MainAgentResult:

        sql_result: SQLAgentResult = self._sql_agent.execute(question, user_id, intent=intent)

        if not sql_result.success:
            return MainAgentResult(
                answer=(
                    f"I wasn't able to query the database for that. "
                    f"{sql_result.error or 'Please try rephrasing your question.'}"
                ),
                error=sql_result.error,
            )

        masked_data = sql_result.masked_rows

        tool_output = self._to_tool_output(masked_data[:10],)

        answer = self._generate_response(
            question=question,
            tool="sql",
            tool_output=tool_output,
            max_tokens=700,
        )

        chart_path = self._decide_chart(
            question=question,
            masked_data=masked_data,
            generate_chart=generate_chart,
            profile=profile,
        )

        return MainAgentResult(
            answer=answer,
            sql=sql_result.sql,
            chart_path=chart_path,
            from_cache=sql_result.from_cache,
        )   

    def _handle_web_search(
        self,
        question: str,
    ) -> MainAgentResult:

        search_result: SearchToolResult = self._web_search_tool.execute(question)

        if search_result.error:
            answer = self._generate_error_response(
                error=search_result.error,
            )

            return MainAgentResult(
                answer=answer,
                error=search_result.error,
            )

        tool_output = self._to_tool_output(
            {
                "summary": search_result.summary,
                "sources": search_result.sources[:3],
            }
        )

        answer = self._generate_response(
            question=question,
            tool="web_search",
            tool_output=tool_output,
            max_tokens=500,
        )

        return MainAgentResult(
            answer=answer,
            web_search_result=search_result,
        )

    def _handle_context(
    self,
    question: str,
    profile: UserProfile,
    ) -> MainAgentResult:
        q = question.lower()
        
        wants_time = any(
        kw in q for kw in ("time", "date", "day", "today", "now", "timezone")
        )
        wants_weather = any(
            kw in q for kw in ("weather", "temperature", "rain", "sunny", "forecast", "hot", "cold")
        )

        # If the question doesn't clearly match either, default to time only
        # (context agent should rarely be reached for pure greetings once Fix 1 is in place)
        if not wants_time and not wants_weather:
            wants_time = True

        time_info = None
        weather_info = None

        if wants_time:
            logger.info("User timezone: %s", profile.timezone)
            time_info = self._context_tools.get_time_info(profile.timezone)

        if wants_weather:
            logger.info("User city: %s", profile.city)
            if profile.city:
                try:
                    weather_info = self._context_tools.get_weather(profile.city)
                except Exception as e:
                    logger.warning("Weather fetch failed: %s", e)
            else:
                weather_info = "No city configured for this user."

        tool_output = self._to_tool_output(
            {
                "timezone": profile.timezone if wants_time else None,
                "current_time": time_info,
                "city": profile.city if wants_weather else None,
                "weather": weather_info,
            }
        )

        answer = self._generate_response(
            question=question,
            tool="context",
            tool_output=tool_output,
            max_tokens=300,
        )

        return MainAgentResult(answer=answer)
    

    @staticmethod
    def _detect_chart_type(
        question: str,
        profile: UserProfile,
    ) -> str:
        q = question.lower()

        if any(kw in q for kw in ("pie", "donut", "doughnut")):
            return "pie"

        if any(kw in q for kw in ("line", "trend", "over time", "timeline", "time series")):
            return "line"

        if any(kw in q for kw in ("bar", "column", "histogram")):
            return "bar"

        return "auto"

    def _resolve_chart_type(
        self,
        chart_type: str,
        masked_data: list,
    ) -> str:
        if chart_type != "auto":
            return chart_type
        try:
            import pandas as pd
            df = pd.DataFrame(masked_data)
            for col in df.columns:
                lowered = col.lower()
                if any(kw in lowered for kw in ("date", "day", "month", "year", "time")):
                    sample = df[col].dropna().astype(str).head(50)
                    if not sample.empty:
                        parsed = pd.to_datetime(sample, errors="coerce")
                        if not parsed.isna().any():
                            return "line"
            return "bar"
        except Exception:
            return "bar"

    def _decide_chart(
        self,
        question: str,
        masked_data: list,
        generate_chart: bool,
        profile: UserProfile,
    ) -> str | None:
        if not masked_data:
            return None
        try:
            import pandas as pd
            chart_type = self._detect_chart_type(question, profile)
            resolved_type = self._resolve_chart_type(chart_type, masked_data)

            if generate_chart:
                decision, reason = True, "Explicit generate_chart=true override."
            else:
                df = pd.DataFrame(masked_data)
                decision, reason = self._visualization_policy.should_generate_chart(
                    question=question,
                    dataframe=df,
                    chart_type=chart_type,
                )

            logger.info("Chart decision: %s — %s", decision, reason)

            if not decision:
                return None

            chart_path = self._viz_tool.create_chart(
                data=masked_data[:100],
                title=question[:60],
                chart_type=resolved_type,
            )
            return chart_path
        except Exception as e:
            logger.warning("Chart generation failed: %s", e)
            return None

    _DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")

    def _format_dates(self, data: Any) -> Any:
        """Recursively convert YYYY-MM-DD strings to DD-MM-YYYY for display."""
        if isinstance(data, dict):
            return {k: self._format_dates(v) for k, v in data.items()}
        if isinstance(data, list):
            return [self._format_dates(item) for item in data]
        if isinstance(data, str) and self._DATE_PATTERN.match(data):
            try:
                return datetime.strptime(data, "%Y-%m-%d").strftime("%d-%m-%Y")
            except ValueError:
                return data
        return data


    
    def _to_tool_output(
        self,
        data: Any,
    ) -> str:
        formatted = self._format_dates(data)
        return json.dumps(
            formatted,
            indent=2,
            default=str,
    )


    def _handle_chart_request(
        self,
        question: str,
        user_id: str,
        profile: UserProfile,
        intent: str = "",
    ) -> MainAgentResult:

        sql_result = self._sql_agent.execute(
            question,
            user_id,
            intent=intent,
        )

        if not sql_result.success or not sql_result.masked_rows:

            answer = self._generate_error_response(
                error=sql_result.error or "No data available for visualization.",
            )

            return MainAgentResult(
                answer=answer,
                error=sql_result.error,
            )

        try:
            chart_path = self._decide_chart(
                question=question,
                masked_data=sql_result.masked_rows,
                generate_chart=False,
                profile=profile,
            )

            tool_output = self._to_tool_output(
                {
                    "records_visualized": len(sql_result.masked_rows[:100]),
                    "chart_path": chart_path,
                }
            )

            answer = self._generate_response(
                question=question,
                tool="visualization",
                tool_output=tool_output,
                max_tokens=300,
            )

            return MainAgentResult(
                answer=answer,
                chart_path=chart_path,
                sql=sql_result.sql,
            )

        except Exception as e:

            answer = self._generate_error_response(
                error=str(e),
            )

            return MainAgentResult(
                answer=answer,
                error=str(e),
            )

    def _handle_direct_answer(
        self,
        question: str,
        session_id: str,
    ) -> MainAgentResult:

        history = conversation_buffer.format_history(
            session_id,
        )

        messages = [
            {
                "role": "system",
                "content": MAIN_SYSTEM_PROMPT,
            },
            {
                "role": "user",
                "content": f"""
    Conversation History

    {history}

    Current User Question

    {question}
    """,
            },
        ]

        answer = observe_llm_call(
            operation="direct_answer",
            model=settings.openai_model,
            prompt=messages,
            callable=lambda: openai_client.chat(
                messages=messages,
                temperature=0.2,
                max_tokens=500,
            ),
        )

        return MainAgentResult(
            answer=answer,
        )

main_agent = MainAgent()