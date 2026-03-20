"""
config/models.py — model registry and per-agent defaults
"""
from dataclasses import dataclass
from typing import Dict


@dataclass(frozen=True)
class ModelConfig:
    id: str
    label: str
    tier: str           # "LLM" | "Flagship" | "SLM"
    max_context: int
    max_output: int
    description: str


MODEL_REGISTRY: Dict[str, ModelConfig] = {
    "claude-sonnet-4-20250514": ModelConfig(
        id="claude-sonnet-4-20250514",
        label="Claude Sonnet 4",
        tier="LLM",
        max_context=200000,
        max_output=8096,
        description="Best balance of intelligence and speed. Default for all agents.",
    ),
    "claude-opus-4-5": ModelConfig(
        id="claude-opus-4-5",
        label="Claude Opus 4.5",
        tier="Flagship",
        max_context=200000,
        max_output=8096,
        description="Maximum reasoning depth. Use for security and compliance agents.",
    ),
    "claude-haiku-4-5-20251001": ModelConfig(
        id="claude-haiku-4-5-20251001",
        label="Claude Haiku 4.5",
        tier="SLM",
        max_context=48000,
        max_output=4096,
        description="Ultra-fast, low cost. Ideal for Gherkin and test data agents.",
    ),
    "claude-sonnet-4-5": ModelConfig(
        id="claude-sonnet-4-5",
        label="Claude Sonnet 4.5",
        tier="LLM",
        max_context=200000,
        max_output=8096,
        description="Strong structured output. Good for script generation.",
    ),
}

# Default model per agent — overridable per request
AGENT_DEFAULT_MODELS: Dict[str, str] = {
    "master":    "claude-sonnet-4-20250514",
    "analyser":  "claude-sonnet-4-20250514",
    "testcase":  "claude-sonnet-4-20250514",
    "gherkin":   "claude-haiku-4-5-20251001",
    "data":      "claude-haiku-4-5-20251001",
    "scripts":   "claude-sonnet-4-20250514",
    "security":  "claude-sonnet-4-20250514",
}

# Max output tokens per agent
AGENT_MAX_TOKENS: Dict[str, int] = {
    "master":    1000,
    "analyser":  1400,
    "testcase":  2800,
    "gherkin":   2800,
    "data":      2800,
    "scripts":   3200,
    "security":  2000,
}
