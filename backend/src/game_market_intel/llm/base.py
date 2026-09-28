"""Shared safe provider errors retained by the formal report pipeline."""


class ProviderError(RuntimeError):
    """Base class for safe errors crossing the provider boundary."""


class ProviderConfigurationError(ProviderError):
    """The selected provider cannot run with the supplied configuration."""


class ProviderExecutionError(ProviderError):
    """A provider request failed without exposing sensitive request details."""
