from pathlib import Path


from agno.os import AgentOS

from agents.agno_knowledge_agent import agno_knowledge_agent
from agents.agno_mcp_agent import agno_mcp_agent
from agents.deep_knowledge_agent import deep_knowledge_agent
from agents.finance_agent import finance_agent
from agents.memory_manager import memory_manager
# from agents.reasoning_research_agent import reasoning_research_agent  # Temporarily disabled - needs PARALLEL_API_KEY
# from agents.research_agent import research_agent  # Temporarily disabled - needs PARALLEL_API_KEY
# from agents.self_learning_research_agent import self_learning_research_agent  # Temporarily disabled - needs PARALLEL_API_KEY
from agents.sql.multi_dataset_agent import multi_dataset_sql_agent as sql_agent
from agents.mcp_data_agent import mcp_data_agent
from agents.youtube_agent import youtube_agent
# from agents.circle_lms_agent import circle_lms_agent  # Temporarily disabled
from db.demo_db import demo_db
# from teams.finance_team import finance_team  # Temporarily disabled - needs PARALLEL_API_KEY
# from workflows.research_workflow import research_workflow  # Temporarily disabled - needs PARALLEL_API_KEY

# ============================================================================
# AgentOS Config
# ============================================================================
os_config_path = str(Path(__file__).parent.joinpath("config.yaml"))

# ============================================================================
# Create AgentOS
# ============================================================================
agent_os = AgentOS(
    id="agentos",
    agents=[
        agno_mcp_agent,
        agno_knowledge_agent,
        finance_agent,
        # research_agent,  # Temporarily disabled - needs PARALLEL_API_KEY
        # reasoning_research_agent,  # Temporarily disabled - needs PARALLEL_API_KEY
        deep_knowledge_agent,
        memory_manager,
        youtube_agent,
        sql_agent,
        mcp_data_agent,
        # circle_lms_agent,  # Temporarily disabled
        # self_learning_research_agent,  # Temporarily disabled - needs PARALLEL_API_KEY
    ],
    teams=[],  # finance_team temporarily disabled - needs PARALLEL_API_KEY
    workflows=[],  # research_workflow temporarily disabled - needs PARALLEL_API_KEY
    config=os_config_path,
    tracing=True,
    tracing_db=demo_db,
)
app = agent_os.get_app()

# ============================================================================
# Run AgentOS
# ============================================================================
if __name__ == "__main__":
    agent_os.serve(app="main:app", host="0.0.0.0", reload=True)
