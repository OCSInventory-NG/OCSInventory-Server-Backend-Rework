# Configuration sections agents and service accounts may read through
# the agent-facing endpoints: /asset/configs/ and the /config/<name>/
# detail route (both require the view_agent_config permission).
AGENT_CONFIG_SECTIONS = ("agent", "deployment", "snmp")
