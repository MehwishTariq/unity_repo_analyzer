# tests/test_crew.py
from pathlib import Path

import pytest
from unittest.mock import MagicMock
from crewai import Task
from src.unity_repo_analyzer.crew import UnityRepoReader
from src.unity_repo_analyzer.helper import llm_initializer

@pytest.fixture
def dummy_crew():
    crew = UnityRepoReader(
        project_name="default_project",
        api_key="test-key",
        provider="openai",
        model="gpt-4o-mini",
    ) #type: ignore
    
    # Use setattr to bypass Pylance's static property checking rule cleanly
    setattr(crew, "inputs", {
        "project_name": "default_project", 
        "repo": "/tmp/FakeUnityPath" if Path("/tmp").exists() else "C:\\FakeUnityPath"
    })
    return crew

def test_writer_task_intercepts_inputs_and_sets_output_file(dummy_crew):
    # Intercept the actual file system checker so it doesn't execute during the test
    mock_output_path = str(Path("MockWorkspace") / "Reports" / "default" / "architecture_report_v5.md")
    
    # Intercept the actual file system checker so it doesn't execute during the test
    dummy_crew.path_resolver.resolve_output_path = MagicMock(
        return_value=mock_output_path
    )

    # Trigger the task builder function method manually
    task = dummy_crew.writer_task()

    # Verify that CrewAI successfully outputs a valid Task type wrapper instance
    assert isinstance(task, Task)
    
    # Verify our dynamic runtime override worked smoothly
    assert task.output_file == mock_output_path
    
    # Verify the underlying utility was triggered with the correct parameters
    dummy_crew.path_resolver.resolve_output_path.assert_called_once_with(project_name="default_project")


def test_openrouter_uses_user_selected_model(monkeypatch):
    captured = {}

    def fake_llm(**kwargs):
        captured.update(kwargs)
        return kwargs

    monkeypatch.setattr(llm_initializer, "LLM", fake_llm)
    result = llm_initializer.get_llm(
        api_key="test-key",
        provider="openrouter",
        model="anthropic/claude-3.5-sonnet",
    )

    assert result["model"] == "anthropic/claude-3.5-sonnet"
    assert result["api_key"] == "test-key"


def test_google_uses_user_selected_model(monkeypatch):
    captured = {}

    def fake_llm(**kwargs):
        captured.update(kwargs)
        return kwargs

    monkeypatch.setattr(llm_initializer, "LLM", fake_llm)
    result = llm_initializer.get_llm(
        api_key="test-key",
        provider="google",
        model="gemini-2.5-flash",
    )

    assert result["model"] == "gemini-2.5-flash"
    assert result["api_key"] == "test-key"


def test_openai_uses_user_selected_model(monkeypatch):
    def fake_llm(**kwargs):
        return kwargs

    monkeypatch.setattr(llm_initializer, "LLM", fake_llm)
    result = llm_initializer.get_llm(
        api_key="test-key",
        provider="openai",
        model="gpt-4.1",
    )

    assert result["model"] == "gpt-4.1"


def test_missing_model_is_rejected(monkeypatch):
    monkeypatch.setattr(
        llm_initializer,
        "LLM",
        lambda **kwargs: kwargs,
    )

    with pytest.raises(ValueError, match="model is required"):
        llm_initializer.get_llm(
            api_key="test-key",
            provider="groq",
            model=None,
        )


def test_get_llm_accepts_provider_specific_options(monkeypatch):
    monkeypatch.setattr(
        llm_initializer,
        "LLM",
        lambda **kwargs: kwargs,
    )

    result = llm_initializer.get_llm(
        api_key="test-key",
        provider="openrouter",
        model="anthropic/claude-3.5-sonnet",
        temperature=0.2,
    )

    assert result["temperature"] == 0.2
    assert result["model"] == "anthropic/claude-3.5-sonnet"