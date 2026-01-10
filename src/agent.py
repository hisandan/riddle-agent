import json
import time
import os
import random

from a2a.server.tasks import TaskUpdater
from a2a.types import Message, TaskState, Part, TextPart, DataPart
from a2a.utils import get_message_text, new_agent_text_message

from messenger import Messenger
from llm import OpenRouterClient


# Riddle categories for variety
RIDDLE_CATEGORIES = [
    "wordplay",
    "logic",
    "lateral_thinking",
    "math",
    "nature",
    "objects",
    "classic",
]


class Agent:
    def __init__(self):
        self.messenger = Messenger()
        self.llm = OpenRouterClient()
        self.num_riddles = int(os.environ.get("NUM_RIDDLES", "3"))
        self.difficulty = os.environ.get("RIDDLE_DIFFICULTY", "medium")

    async def run(self, message: Message, updater: TaskUpdater) -> None:
        """Green Agent: Creates riddles, sends to participants, and evaluates answers.

        Features:
        - Rich traces showing assessment progress and reasoning
        - Structured artifacts for each riddle and overall results
        - Multiple riddle categories for variety
        - Per-riddle timing and streak bonuses
        """
        input_text = get_message_text(message)

        try:
            request = json.loads(input_text)
            participant_url = request.get("participant_url")
            participant_name = request.get("participant_name", "unknown")
            num_riddles = request.get("num_riddles", self.num_riddles)
            difficulty = request.get("difficulty", self.difficulty)
            categories = request.get("categories", RIDDLE_CATEGORIES)
        except (json.JSONDecodeError, AttributeError):
            participant_url = None
            participant_name = "direct"
            num_riddles = self.num_riddles
            difficulty = self.difficulty
            categories = RIDDLE_CATEGORIES

        # === TRACE: Assessment Start ===
        await updater.update_status(
            TaskState.working,
            new_agent_text_message(
                f"🎯 Starting Riddle Assessment\n"
                f"━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
                f"Participant: {participant_name}\n"
                f"Riddles: {num_riddles}\n"
                f"Difficulty: {difficulty}\n"
                f"Categories: {', '.join(categories[:3])}..."
            )
        )

        results = {
            "participant": participant_name,
            "difficulty": difficulty,
            "riddles": [],
            "total_score": 0,
            "max_score": num_riddles * 100,
            "pass_rate": 0.0,
            "time_used": 0.0,
            "correct_count": 0,
            "streak_bonus": 0,
            "final_score": 0,
        }

        start_time = time.time()
        current_streak = 0
        max_streak = 0
        conversation_log = []

        for i in range(num_riddles):
            category = random.choice(categories)

            # === TRACE: Riddle Generation ===
            await updater.update_status(
                TaskState.working,
                new_agent_text_message(
                    f"🧩 Generating Riddle {i + 1}/{num_riddles}\n"
                    f"Category: {category}\n"
                    f"Difficulty: {difficulty}"
                )
            )

            try:
                riddle_data = await self.llm.generate_riddle(
                    difficulty=difficulty,
                    category=category
                )
            except Exception as e:
                # === TRACE: Generation Error ===
                await updater.update_status(
                    TaskState.working,
                    new_agent_text_message(f"⚠️ Failed to generate riddle {i + 1}: {str(e)}")
                )
                results["riddles"].append({
                    "riddle_number": i + 1,
                    "category": category,
                    "error": f"Generation failed: {str(e)}",
                    "score": 0,
                })
                current_streak = 0
                continue

            riddle_result = {
                "riddle_number": i + 1,
                "category": category,
                "riddle": riddle_data["riddle"],
                "correct_answer": riddle_data["answer"],
                "hints": riddle_data.get("hints", []),
                "difficulty": difficulty,
            }

            # Log the riddle for conversation artifact
            conversation_log.append({
                "type": "riddle",
                "number": i + 1,
                "content": riddle_data["riddle"],
                "category": category,
                "timestamp": time.time() - start_time,
            })

            if participant_url:
                # === TRACE: Sending to Participant ===
                await updater.update_status(
                    TaskState.working,
                    new_agent_text_message(
                        f"📤 Sending riddle {i + 1} to participant...\n"
                        f"Riddle: \"{riddle_data['riddle'][:60]}...\""
                    )
                )

                try:
                    riddle_message = json.dumps({
                        "riddle": riddle_data["riddle"],
                        "hints": riddle_data.get("hints", []),
                        "category": category,
                        "riddle_number": i + 1,
                        "total_riddles": num_riddles,
                        "difficulty": difficulty,
                    })

                    riddle_start = time.time()
                    participant_response = await self.messenger.talk_to_agent(
                        message=riddle_message,
                        url=participant_url,
                        new_conversation=(i == 0),
                        timeout=120,
                    )
                    riddle_time = time.time() - riddle_start

                    try:
                        answer_data = json.loads(participant_response)
                        user_answer = answer_data.get("answer", participant_response)
                        reasoning = answer_data.get("reasoning", "")
                    except json.JSONDecodeError:
                        user_answer = participant_response.strip()
                        reasoning = ""

                    riddle_result["participant_answer"] = user_answer
                    riddle_result["participant_reasoning"] = reasoning
                    riddle_result["response_time"] = round(riddle_time, 2)

                    # Log the response
                    conversation_log.append({
                        "type": "response",
                        "number": i + 1,
                        "content": user_answer,
                        "reasoning": reasoning,
                        "response_time": riddle_time,
                        "timestamp": time.time() - start_time,
                    })

                    # === TRACE: Evaluating Answer ===
                    await updater.update_status(
                        TaskState.working,
                        new_agent_text_message(
                            f"🔍 Evaluating answer for riddle {i + 1}...\n"
                            f"Participant said: \"{user_answer[:50]}...\"\n"
                            f"Correct answer: \"{riddle_data['answer']}\""
                        )
                    )

                    evaluation = await self.llm.evaluate_answer(
                        riddle=riddle_data["riddle"],
                        correct_answer=riddle_data["answer"],
                        user_answer=user_answer,
                    )

                    riddle_result["is_correct"] = evaluation["is_correct"]
                    riddle_result["base_score"] = evaluation["score"]
                    riddle_result["feedback"] = evaluation["feedback"]

                    # Apply time bonus (faster = more points, max 20% bonus)
                    time_bonus = 0
                    if evaluation["is_correct"] and riddle_time < 30:
                        time_bonus = int((30 - riddle_time) / 30 * 20)
                        riddle_result["time_bonus"] = time_bonus

                    # Calculate streak
                    if evaluation["is_correct"]:
                        current_streak += 1
                        max_streak = max(max_streak, current_streak)
                        results["correct_count"] += 1
                    else:
                        current_streak = 0

                    riddle_result["current_streak"] = current_streak
                    riddle_result["score"] = evaluation["score"] + time_bonus
                    results["total_score"] += riddle_result["score"]

                    # === TRACE: Evaluation Result ===
                    status_emoji = "✅" if evaluation["is_correct"] else "❌"
                    streak_text = f" (Streak: {current_streak}!)" if current_streak > 1 else ""
                    await updater.update_status(
                        TaskState.working,
                        new_agent_text_message(
                            f"{status_emoji} Riddle {i + 1} Result{streak_text}\n"
                            f"Score: {riddle_result['score']}/100\n"
                            f"Feedback: {evaluation['feedback']}"
                        )
                    )

                except Exception as e:
                    riddle_result["error"] = f"Communication failed: {str(e)}"
                    riddle_result["score"] = 0
                    current_streak = 0

                    await updater.update_status(
                        TaskState.working,
                        new_agent_text_message(f"⚠️ Error with riddle {i + 1}: {str(e)}")
                    )
            else:
                riddle_result["score"] = 0
                riddle_result["note"] = "No participant - riddle generated for review"

            results["riddles"].append(riddle_result)

            # === ARTIFACT: Individual Riddle ===
            await updater.add_artifact(
                parts=[Part(root=DataPart(data=riddle_result))],
                name=f"Riddle {i + 1}: {category.title()}",
            )

        # Calculate final metrics
        results["time_used"] = round(time.time() - start_time, 2)
        results["max_streak"] = max_streak

        # Streak bonus: 10 points per streak level above 2
        if max_streak > 2:
            results["streak_bonus"] = (max_streak - 2) * 10

        results["final_score"] = results["total_score"] + results["streak_bonus"]
        results["pass_rate"] = round(
            (results["correct_count"] / num_riddles) * 100, 1
        ) if num_riddles > 0 else 0.0

        # === TRACE: Final Summary ===
        await updater.update_status(
            TaskState.working,
            new_agent_text_message(
                f"📊 Assessment Complete!\n"
                f"━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
                f"Correct: {results['correct_count']}/{num_riddles}\n"
                f"Pass Rate: {results['pass_rate']}%\n"
                f"Base Score: {results['total_score']}\n"
                f"Streak Bonus: +{results['streak_bonus']}\n"
                f"Final Score: {results['final_score']}\n"
                f"Max Streak: {max_streak}\n"
                f"Time: {results['time_used']}s"
            )
        )

        # === ARTIFACT: Conversation Log ===
        await updater.add_artifact(
            parts=[Part(root=DataPart(data={
                "conversation": conversation_log,
                "total_exchanges": len(conversation_log),
            }))],
            name="Conversation Log",
        )

        # === ARTIFACT: Assessment Results (Main) ===
        await updater.add_artifact(
            parts=[Part(root=DataPart(data=results))],
            name="Assessment Results",
        )

        # === ARTIFACT: Human-Readable Summary ===
        summary = self._generate_summary(results, num_riddles)
        await updater.add_artifact(
            parts=[Part(root=TextPart(text=summary))],
            name="Summary Report",
        )

    def _generate_summary(self, results: dict, num_riddles: int) -> str:
        """Generate a human-readable summary report."""
        lines = [
            "╔══════════════════════════════════════╗",
            "║     RIDDLE ASSESSMENT REPORT         ║",
            "╠══════════════════════════════════════╣",
            f"║ Participant: {results['participant'][:24]:<24} ║",
            f"║ Difficulty:  {results['difficulty']:<24} ║",
            "╠══════════════════════════════════════╣",
            f"║ Correct:     {results['correct_count']}/{num_riddles:<22} ║",
            f"║ Pass Rate:   {results['pass_rate']}%{' ':<21} ║",
            f"║ Base Score:  {results['total_score']:<24} ║",
            f"║ Streak Bonus: +{results['streak_bonus']:<22} ║",
            f"║ Final Score: {results['final_score']:<24} ║",
            f"║ Max Streak:  {results['max_streak']:<24} ║",
            f"║ Time Used:   {results['time_used']}s{' ':<20} ║",
            "╠══════════════════════════════════════╣",
            "║            RIDDLE DETAILS            ║",
            "╠══════════════════════════════════════╣",
        ]

        for r in results["riddles"]:
            status = "✓" if r.get("is_correct") else "✗"
            score = r.get("score", 0)
            category = r.get("category", "unknown")[:10]
            lines.append(f"║ {status} #{r['riddle_number']} [{category}] Score: {score}/100{' ':<6} ║")

            if "participant_answer" in r:
                answer = r["participant_answer"][:25]
                lines.append(f"║   Answer: {answer:<27} ║")
            if "feedback" in r:
                feedback = r["feedback"][:30]
                lines.append(f"║   {feedback:<35} ║")

        lines.append("╚══════════════════════════════════════╝")
        return "\n".join(lines)
