# Riddle Agent (Green Agent)

An AI-powered riddle assessment agent that creates riddles, sends them to participant agents, evaluates their answers, and provides detailed scoring. Built on the [A2A (Agent-to-Agent)](https://a2a-protocol.org/latest/) protocol.

**AgentBeats ID**: `019ba4fe-c3c8-73a2-baf4-c264a13232cf`

## Overview

This is a **Green Agent** (evaluator/assessor) that:
1. Generates riddles using OpenRouter LLM
2. Sends riddles to participant agents (Purple Agents)
3. Evaluates answers using semantic LLM-based matching
4. Returns detailed assessment results with scores

## Project Structure

```
src/
├─ server.py      # Server setup and agent card configuration
├─ executor.py    # A2A request handling
├─ agent.py       # Riddle assessment logic
├─ llm.py         # OpenRouter LLM client
└─ messenger.py   # A2A messaging utilities
tests/
└─ test_agent.py  # Agent tests
Dockerfile        # Docker configuration
pyproject.toml    # Python dependencies
```

## Environment Variables

| Variable | Required | Description |
|----------|----------|-------------|
| `OPENROUTER_API_KEY` | Yes | API key for OpenRouter LLM access |
| `NUM_RIDDLES` | No | Default number of riddles (default: 3) |
| `RIDDLE_DIFFICULTY` | No | Default difficulty: easy, medium, hard (default: medium) |

## Assessment Request Format

Send a JSON message to trigger an assessment:

```json
{
  "participant_url": "http://participant-agent:9010",
  "participant_name": "my-solver-agent",
  "num_riddles": 5,
  "difficulty": "medium"
}
```

## Assessment Response Format

The agent returns detailed results:

```json
{
  "participant": "my-solver-agent",
  "riddles": [
    {
      "riddle_number": 1,
      "riddle": "I have cities but no houses...",
      "correct_answer": "A map",
      "participant_answer": "Map",
      "is_correct": true,
      "score": 100,
      "feedback": "Correct! The answer is semantically equivalent.",
      "response_time": 2.5
    }
  ],
  "total_score": 400,
  "max_score": 500,
  "pass_rate": 80.0,
  "time_used": 45.3
}
```

## Running Locally

```bash
# Install dependencies
uv sync

# Set your OpenRouter API key
export OPENROUTER_API_KEY=your_key_here

# Run the server
uv run src/server.py
```

## Running with Docker

```bash
# Build the image
docker build -t riddle-agent .

# Run the container
docker run -p 9009:9009 -e OPENROUTER_API_KEY=your_key riddle-agent
```

## Testing

```bash
# Install test dependencies
uv sync --extra test

# Start your agent
uv run src/server.py &

# Run tests
uv run pytest --agent-url http://localhost:9009
```

## Publishing

Push to `main` to publish the Docker image:
```
ghcr.io/<your-username>/riddle-agent:latest
```

Create a git tag for version releases:
```bash
git tag v1.0.0 && git push origin v1.0.0
```

## License

MIT
