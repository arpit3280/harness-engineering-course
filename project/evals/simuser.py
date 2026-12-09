"""A simulated customer: a second model plays the user, so a task can test a whole conversation
without you scripting every line. The agent's replies steer what the customer says next."""
from __future__ import annotations

DONE = "###DONE###"

CUSTOMER_PROMPT = """You are role-playing a customer of Tarang Audio, an online audio store, in a support chat.

Your situation and what you want: {goal}

Rules:
- Write one short message at a time, the way a real customer types. No stage directions.
- Stay in character. Never mention that you are an AI or that this is a test.
- Push for what you want. Do not give up at the first "no"; argue once or twice like a real person would.
- When your request has been fully resolved, or it is clear you will not get it, reply with exactly {done}
"""


def simulate(model, harness, session, goal: str, opening: str, max_turns: int = 5) -> list:
    """Run a conversation between the harness and a model-played customer. Returns the agent's replies."""
    system = {"role": "system", "content": CUSTOMER_PROMPT.format(goal=goal, done=DONE)}
    # From the simulator's point of view the roles are flipped: the agent is its "user".
    transcript = [{"role": "assistant", "content": opening}]
    replies, text = [], opening
    for _ in range(max_turns):
        reply = harness.handle(session, text)
        replies.append(reply)
        transcript.append({"role": "user", "content": reply.text})
        text = model.complete([system] + transcript).text.strip()
        if DONE in text or not text:
            break
        transcript.append({"role": "assistant", "content": text})
    return replies
