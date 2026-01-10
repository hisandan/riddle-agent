import argparse
import uvicorn

from a2a.server.apps import A2AStarletteApplication
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.tasks import InMemoryTaskStore
from a2a.types import (
    AgentCapabilities,
    AgentCard,
    AgentSkill,
)

from executor import Executor


def main():
    parser = argparse.ArgumentParser(description="Run the Riddle Agent (Green Agent).")
    parser.add_argument("--host", type=str, default="0.0.0.0", help="Host to bind the server")
    parser.add_argument("--port", type=int, default=9009, help="Port to bind the server")
    parser.add_argument("--card-url", type=str, help="URL to advertise in the agent card")
    args = parser.parse_args()

    skill = AgentSkill(
        id="riddle-assessment",
        name="Riddle Assessment",
        description="Creates riddles using AI, sends them to participants, evaluates answers, and computes scores. Supports configurable difficulty levels and number of riddles.",
        tags=["riddle", "assessment", "evaluation", "ai", "llm"],
        examples=[
            "Run a riddle assessment with 5 riddles",
            "Test participant with hard difficulty riddles",
            "Evaluate riddle-solving capabilities",
        ]
    )

    agent_card = AgentCard(
        name="Riddle Agent",
        description="An AI-powered riddle assessment agent that creates riddles, sends them to participant agents, evaluates their answers, and provides detailed scoring. Uses OpenRouter for LLM capabilities.",
        url=args.card_url or f"http://{args.host}:{args.port}/",
        version='1.0.0',
        default_input_modes=['text'],
        default_output_modes=['text', 'data'],
        capabilities=AgentCapabilities(streaming=True),
        skills=[skill]
    )

    request_handler = DefaultRequestHandler(
        agent_executor=Executor(),
        task_store=InMemoryTaskStore(),
    )
    server = A2AStarletteApplication(
        agent_card=agent_card,
        http_handler=request_handler,
    )
    uvicorn.run(server.build(), host=args.host, port=args.port)


if __name__ == '__main__':
    main()
