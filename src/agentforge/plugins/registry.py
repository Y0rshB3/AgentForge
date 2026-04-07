"""Plugin system para registro dinámico de agentes personalizados.

Permite registrar agentes custom de 3 formas:

1. Via archivo YAML de configuración (agents.yml):

    agents:
      - name: devops
        module: my_agents.devops
        class: DevOpsAgent
        model: anthropic/claude-sonnet-4-20250514
        description: Maneja infraestructura y CI/CD

2. Via API REST:

    PUT /api/v1/plugins/agents/devops
    {"module": "my_agents.devops", "class_name": "DevOpsAgent"}

3. Via código Python:

    from agentforge.plugins.registry import plugin_registry
    plugin_registry.register_agent("devops", DevOpsAgent)

Los agentes custom deben heredar de BaseAgent e implementar:
    - agent_type (property)
    - execute(subtask, context, workspace_path) -> AgentResult
"""

import importlib
import logging
from pathlib import Path

import yaml

from agentforge.agents.base import BaseAgent

logger = logging.getLogger(__name__)


class AgentPluginConfig:
    """Configuración de un agente registrado como plugin."""

    def __init__(
        self,
        name: str,
        agent_class: type[BaseAgent] | None = None,
        module: str | None = None,
        class_name: str | None = None,
        model: str | None = None,
        description: str = "",
    ):
        self.name = name
        self._agent_class = agent_class
        self.module = module
        self.class_name = class_name
        self.model = model
        self.description = description

    def get_agent_class(self) -> type[BaseAgent]:
        """Resuelve la clase del agente (carga dinámica si es necesario)."""
        if self._agent_class is not None:
            return self._agent_class

        if not self.module or not self.class_name:
            raise ValueError(f"Plugin '{self.name}': module and class_name required for dynamic loading")

        # Security: only allow imports from safe module prefixes
        allowed_prefixes = ("agentforge.", "agentforge_plugins.")
        if not any(self.module.startswith(p) for p in allowed_prefixes):
            raise ImportError(
                f"Plugin '{self.name}': module '{self.module}' not allowed. "
                f"Must start with: {', '.join(allowed_prefixes)}"
            )

        try:
            mod = importlib.import_module(self.module)
            cls = getattr(mod, self.class_name)

            if not (isinstance(cls, type) and issubclass(cls, BaseAgent)):
                raise TypeError(f"'{self.class_name}' must inherit from BaseAgent")

            self._agent_class = cls
            return cls
        except ImportError as e:
            raise ImportError(f"Plugin '{self.name}': could not import module '{self.module}': {e}") from e

    def create_instance(self) -> BaseAgent:
        """Crea una instancia del agente."""
        cls = self.get_agent_class()
        return cls()


class PluginRegistry:
    """Registro central de plugins/agentes custom."""

    def __init__(self):
        self._agents: dict[str, AgentPluginConfig] = {}
        self._loaded_config_path: str | None = None

    def register_agent(
        self,
        name: str,
        agent_class: type[BaseAgent] | None = None,
        module: str | None = None,
        class_name: str | None = None,
        model: str | None = None,
        description: str = "",
    ) -> None:
        """Registra un agente custom en el registry."""
        config = AgentPluginConfig(
            name=name,
            agent_class=agent_class,
            module=module,
            class_name=class_name,
            model=model,
            description=description,
        )

        # Validar que la clase es correcta si se provee directamente
        if agent_class is not None and not (isinstance(agent_class, type) and issubclass(agent_class, BaseAgent)):
            raise TypeError(f"'{agent_class}' must inherit from BaseAgent")

        self._agents[name] = config
        logger.info("Registered plugin agent: %s%s", name, f" ({description})" if description else "")

    def unregister_agent(self, name: str) -> None:
        """Elimina un agente del registry."""
        if name in self._agents:
            del self._agents[name]
            logger.info("Unregistered plugin agent: %s", name)

    def get_agent(self, name: str) -> BaseAgent | None:
        """Obtiene una instancia del agente si está registrado, None si no."""
        config = self._agents.get(name)
        if config is None:
            return None
        try:
            return config.create_instance()
        except Exception:
            logger.exception("Failed to create plugin agent: %s", name)
            return None

    def has_agent(self, name: str) -> bool:
        return name in self._agents

    def list_agents(self) -> list[dict]:
        """Lista todos los agentes registrados como plugins."""
        return [
            {
                "name": name,
                "module": config.module,
                "class": config.class_name or (config._agent_class.__name__ if config._agent_class else None),
                "model": config.model,
                "description": config.description,
            }
            for name, config in self._agents.items()
        ]

    def load_from_yaml(self, config_path: str) -> int:
        """Carga agentes desde un archivo YAML.

        Formato:
            agents:
              - name: devops
                module: my_agents.devops
                class: DevOpsAgent
                model: anthropic/claude-sonnet-4-20250514
                description: Maneja infraestructura

        Returns: número de agentes cargados.
        """
        path = Path(config_path)
        if not path.exists():
            logger.debug("Plugin config not found: %s", config_path)
            return 0

        try:
            data = yaml.safe_load(path.read_text())
        except Exception:
            logger.exception("Failed to parse plugin config: %s", config_path)
            return 0

        if not data or "agents" not in data:
            return 0

        count = 0
        for agent_def in data["agents"]:
            try:
                self.register_agent(
                    name=agent_def["name"],
                    module=agent_def.get("module"),
                    class_name=agent_def.get("class"),
                    model=agent_def.get("model"),
                    description=agent_def.get("description", ""),
                )
                count += 1
            except Exception:
                logger.exception("Failed to register plugin agent: %s", agent_def.get("name"))

        self._loaded_config_path = config_path
        logger.info("Loaded %d plugin agents from %s", count, config_path)
        return count


# Singleton global
plugin_registry = PluginRegistry()
