"""Tests for Langfuse observability client — no network calls."""

from __future__ import annotations

import logging
logging.disable(logging.CRITICAL)

from unittest.mock import MagicMock, patch

import pytest

from app.observability import get_client, is_enabled


# ---------------------------------------------------------------------------
# Disabled (no credentials)
# ---------------------------------------------------------------------------

class TestDisabled:
    def test_is_enabled_returns_false_when_disabled(self):
        assert is_enabled() is False

    def test_get_client_returns_none_when_disabled(self):
        assert get_client() is None


# ---------------------------------------------------------------------------
# Enabled (with credentials)
# ---------------------------------------------------------------------------

class TestEnabled:
    @patch("app.observability.langfuse_client.Langfuse")
    @patch("app.observability.langfuse_client.settings")
    def test_is_enabled_returns_true(
        self, mock_settings, mock_langfuse_cls,
    ):
        from app.observability import langfuse_client as lf

        mock_settings.langfuse_public_key = "pk-test"
        mock_settings.langfuse_secret_key = "sk-test"
        mock_settings.langfuse_host = "https://cloud.langfuse.com"
        mock_langfuse_cls.return_value = MagicMock()

        lf._reset()
        lf._initialize()

        assert lf.is_enabled() is True
        assert lf.get_client() is not None

    @patch("app.observability.langfuse_client.Langfuse")
    @patch("app.observability.langfuse_client.settings")
    def test_initializes_langfuse_with_correct_args(
        self, mock_settings, mock_langfuse_cls,
    ):
        from app.observability import langfuse_client as lf

        mock_settings.langfuse_public_key = "pk-test"
        mock_settings.langfuse_secret_key = "sk-test"
        mock_settings.langfuse_host = "https://custom.langfuse.com"
        mock_langfuse_cls.return_value = MagicMock()

        lf._reset()
        lf._initialize()

        mock_langfuse_cls.assert_called_once_with(
            public_key="pk-test",
            secret_key="sk-test",
            host="https://custom.langfuse.com",
        )

    @patch("app.observability.langfuse_client.Langfuse")
    @patch("app.observability.langfuse_client.settings")
    def test_disabled_when_only_public_key_missing(
        self, mock_settings, mock_langfuse_cls,
    ):
        from app.observability import langfuse_client as lf

        mock_settings.langfuse_public_key = ""
        mock_settings.langfuse_secret_key = "sk-test"
        mock_settings.langfuse_host = "https://cloud.langfuse.com"

        lf._reset()
        lf._initialize()

        assert lf.is_enabled() is False
        mock_langfuse_cls.assert_not_called()


# ---------------------------------------------------------------------------
# Singleton behavior
# ---------------------------------------------------------------------------

class TestSingleton:
    @patch("app.observability.langfuse_client.Langfuse")
    @patch("app.observability.langfuse_client.settings")
    def test_get_client_returns_same_instance(
        self, mock_settings, mock_langfuse_cls,
    ):
        from app.observability import langfuse_client as lf

        mock_settings.langfuse_public_key = "pk-test"
        mock_settings.langfuse_secret_key = "sk-test"
        mock_settings.langfuse_host = "https://cloud.langfuse.com"
        mock_client = MagicMock()
        mock_langfuse_cls.return_value = mock_client

        lf._reset()
        lf._initialize()

        c1 = lf.get_client()
        c2 = lf.get_client()
        assert c1 is c2
        assert c1 is mock_client


# ---------------------------------------------------------------------------
# Flush and shutdown
# ---------------------------------------------------------------------------

class TestFlushShutdown:
    @patch("app.observability.langfuse_client.Langfuse")
    @patch("app.observability.langfuse_client.settings")
    def test_flush_calls_client_flush(
        self, mock_settings, mock_langfuse_cls,
    ):
        from app.observability import langfuse_client as lf

        mock_settings.langfuse_public_key = "pk-test"
        mock_settings.langfuse_secret_key = "sk-test"
        mock_settings.langfuse_host = "https://cloud.langfuse.com"
        mock_client = MagicMock()
        mock_langfuse_cls.return_value = mock_client

        lf._reset()
        lf._initialize()
        lf.flush()

        mock_client.flush.assert_called_once()

    @patch("app.observability.langfuse_client.Langfuse")
    @patch("app.observability.langfuse_client.settings")
    def test_shutdown_calls_client_flush(
        self, mock_settings, mock_langfuse_cls,
    ):
        from app.observability import langfuse_client as lf

        mock_settings.langfuse_public_key = "pk-test"
        mock_settings.langfuse_secret_key = "sk-test"
        mock_settings.langfuse_host = "https://cloud.langfuse.com"
        mock_client = MagicMock()
        mock_langfuse_cls.return_value = mock_client

        lf._reset()
        lf._initialize()
        lf.shutdown()

        mock_client.flush.assert_called_once()

    @patch("app.observability.langfuse_client.Langfuse")
    @patch("app.observability.langfuse_client.settings")
    def test_flush_does_not_raise_when_disabled(
        self, mock_settings, mock_langfuse_cls,
    ):
        from app.observability import langfuse_client as lf

        mock_settings.langfuse_public_key = ""
        mock_settings.langfuse_secret_key = ""
        mock_settings.langfuse_host = "https://cloud.langfuse.com"

        lf._reset()
        lf._initialize()

        lf.flush()
        lf.shutdown()


# ---------------------------------------------------------------------------
# Cleanup — reset between tests so other tests are unaffected
# ---------------------------------------------------------------------------

@pytest.fixture(autouse=True)
def _reset_langfuse():
    from app.observability import langfuse_client as lf
    lf._reset()
    yield
    lf._reset()
