"""Plugin registry for discovering and managing AI plugins."""

from typing import Type

from src.core.config import settings
from src.core.logging import get_logger
from src.processing.plugins.base import AIPlugin
from src.processing.plugins.placeholder import PlaceholderPlugin

logger = get_logger(__name__)

# Registry of available plugins
_AVAILABLE_PLUGINS: dict[str, Type[AIPlugin]] = {
    "placeholder": PlaceholderPlugin,
    # Add more plugins here as they are developed:
    # "lvo_detector": LVODetectorPlugin,
    # "ich_detector": ICHDetectorPlugin,
}


class PluginRegistry:
    """
    Registry for managing AI processing plugins.

    The registry discovers available plugins and instantiates
    only those enabled in configuration.
    """

    def __init__(self) -> None:
        """Initialize the plugin registry."""
        self._plugins: dict[str, AIPlugin] = {}
        self._load_enabled_plugins()

    def _load_enabled_plugins(self) -> None:
        """Load plugins that are enabled in configuration."""
        for plugin_name in settings.enabled_plugins:
            if plugin_name in _AVAILABLE_PLUGINS:
                try:
                    plugin_class = _AVAILABLE_PLUGINS[plugin_name]
                    plugin_instance = plugin_class()
                    self._plugins[plugin_name] = plugin_instance
                    logger.info(
                        "Loaded plugin",
                        plugin=plugin_name,
                        version=plugin_instance.version,
                        modalities=plugin_instance.supported_modalities,
                    )
                except Exception as e:
                    logger.error(
                        "Failed to load plugin",
                        plugin=plugin_name,
                        error=str(e),
                    )
            else:
                logger.warning(
                    "Unknown plugin in configuration",
                    plugin=plugin_name,
                    available=list(_AVAILABLE_PLUGINS.keys()),
                )

    def get_plugin(self, name: str) -> AIPlugin | None:
        """Get a specific plugin by name."""
        return self._plugins.get(name)

    def get_plugins_for_modality(self, modality: str) -> list[AIPlugin]:
        """Get all plugins that support the given modality."""
        return [
            plugin
            for plugin in self._plugins.values()
            if plugin.supports_modality(modality)
        ]

    def get_all_plugins(self) -> list[AIPlugin]:
        """Get all loaded plugins."""
        return list(self._plugins.values())

    def list_plugins(self) -> list[dict]:
        """List all loaded plugins with their metadata."""
        return [
            {
                "name": plugin.name,
                "version": plugin.version,
                "description": plugin.description,
                "modalities": plugin.supported_modalities,
            }
            for plugin in self._plugins.values()
        ]


# Global registry instance
_registry: PluginRegistry | None = None


def get_registry() -> PluginRegistry:
    """Get the global plugin registry instance."""
    global _registry
    if _registry is None:
        _registry = PluginRegistry()
    return _registry


def register_plugin(name: str, plugin_class: Type[AIPlugin]) -> None:
    """
    Register a new plugin class.

    This allows external code to add plugins without modifying the registry.

    Args:
        name: Unique name for the plugin
        plugin_class: The plugin class (not instance)
    """
    _AVAILABLE_PLUGINS[name] = plugin_class
    logger.info("Registered new plugin class", plugin=name)
