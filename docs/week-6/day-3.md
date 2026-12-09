# Day 3: Kill switch and hooks

<div class="lesson-meta">

**Stage 7: Permissions & Gates.** Covers *Kill Switch* and the technology *Hooks*.

**Time:** 40 minutes reading, 90 minutes practice.

</div>

## Where we are

Gates decide about one action at a time. Two things are still missing. There is no way to stop *everything* when something is badly wrong. And you have been told twice that gates and other pieces "attach to the loop" without seeing how. Today covers both: the biggest red button, and the mechanism that lets you add behaviour to the loop without editing it.

## Forty-five minutes

On the morning of 1 August 2012, Knight Capital, one of the largest trading firms in the United States, switched on new software. On one of its eight servers the deployment had gone wrong, and an old, long-retired piece of code came back to life. When the market opened, that server began sending orders nobody intended, thousands per second.

It took the firm's staff about 45 minutes to stop it. In that time the system had bought billions of dollars of shares it did not want. The loss was around 440 million dollars, more than the company could absorb. It needed a rescue within days, and within a year it had been taken over.

The engineers could see that something was wrong almost immediately. What they did not have was a quick, rehearsed way to make it stop. They tried to fix the software while it was running, and one of their attempts made things worse.

An automated system that acts in the world needs a way to be stopped that does not depend on first understanding what is wrong with it.

## The kill switch

> A **kill switch** is a control, outside the agent, that halts all of its activity at once.

Good ones share six properties.

**Outside the agent's reach.** The model cannot switch it off, argue with it, or route around it. It is not a tool and it is not in the prompt.

**Checked constantly.** A switch that is consulted once at startup stops nothing that is already running. It has to be checked before every step that matters.

**Simple.** In an emergency nobody should need to remember a procedure. One command, or one file.

**Usable by whoever is on duty.** The person who notices at 3 a.m. should not have to find an engineer.

**Stops first, explains later.** It does not try to diagnose. Diagnosis comes when the damage has stopped growing.

**Tested.** A switch nobody has ever pulled is a guess. You pull it today.

Sahayak's is a file:

<!-- check: project/sahayak/permissions.py -->
```python
class KillSwitch:
    """A file. If it exists, the agent does nothing. Anyone on the team can create it."""

    def __init__(self, path: str | Path):
        self.path = Path(path)

    def engaged(self) -> bool:
        return self.path.exists()

    def engage(self, why: str = "") -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(why or "stopped by operator")

    def release(self) -> None:
        self.path.unlink(missing_ok=True)
```

A file is about the simplest shared signal there is. Every Sahayak process that uses the same working directory sees it. Creating it needs no special tool. Its content records why it was engaged. In a larger deployment the same role is played by a feature flag or a row in a database, with the same behaviour.

The loop checks it in two places: before every model call, and again before every tool call.

<!-- check: project/sahayak/agent.py -->
```python
    def _check_stop(self) -> None:
        if self.config.gates and self.kill_switch.engaged():
            raise Halt("kill_switch")
```

The second check matters. Suppose the switch is engaged while a model call is in flight, and the model comes back asking for a refund. The check before the tool runs catches it. No action starts after the switch is thrown.

It raises the same `Halt` you built in Week 5, with one difference in how the turn ends. For every other halt, the harness hands the conversation to a human and writes a note. For the kill switch it does nothing of the kind:

<!-- check: project/sahayak/agent.py -->
```python
        if reason == "kill_switch":
            text, status = UNAVAILABLE_TEXT, "unavailable"
```

When you have thrown the switch because the agent may be misbehaving, you do not want it creating hundreds of handover tickets on its way out. It says it is unavailable, and stops.

### Smaller switches

One switch for everything is the last resort. In practice you want a range, from narrow to total:

| Scope | What it stops | Sahayak's version |
| --- | --- | --- |
| One conversation | A single session | End the session. The step budget and loop guard do this automatically |
| One capability | A tool, everywhere | Remove it from `RULES`. With an allowlist, that is enough to deny it |
| Spending | All model calls, once a limit is reached | The ledger from setup, which trips by itself |
| Everything | All activity | The `STOP` file |

The narrow ones are used far more often than the total one. If refunds are going wrong, disable refunds and leave order lookups working. A good incident response starts at the narrowest switch that contains the problem.

The ledger is worth a second look. It is a kill switch that nobody has to pull: it trips automatically when spending reaches the budget. The most reliable safety controls are the ones that do not need a person to notice anything.

## Hooks

Now look at how all of this is attached. You have added permission gates and a kill switch. Next week you will add tracing and failure detectors. If each of those were written into the loop, `_run` would be several hundred lines long, every new piece would risk breaking the cycle at its centre, and removing a piece for an experiment would mean editing code.

> A **hook** is a named point in the loop where the loop announces what it is about to do, or has just done, and other code can listen, record, or object.

The loop publishes events. It knows nothing about who is listening.

<!-- check: project/sahayak/hooks.py -->
```python
EVENTS = ("turn_start", "before_model", "after_model", "before_tool", "after_tool",
          "before_reply", "turn_end", "halt")


@dataclass
class Block:
    """Returned by a hook to stop the action it was told about."""
    reason: str
    payload: dict = field(default_factory=dict)   # what the model is shown instead of the tool's result
    outcome: str = "denied"                       # denied | pending


class Hooks:
    def __init__(self):
        self._subscribers: dict[str, list[Callable]] = defaultdict(list)

    def on(self, event: str, fn: Callable) -> Callable:
        if event not in EVENTS:
            raise ValueError(f"unknown hook event '{event}' (known: {EVENTS})")
        self._subscribers[event].append(fn)
        return fn

    def emit(self, event: str, **payload) -> Block | None:
        """Tell every subscriber. The first one to return a Block wins and the rest are skipped."""
        for fn in self._subscribers[event]:
            verdict = fn(**payload)
            if isinstance(verdict, Block):
                return verdict
        return None
```

That is the entire mechanism: a dictionary from event names to lists of functions. It has two operations.

`on(event, fn)` subscribes a function. An unknown event name is an error, so a typo is caught the moment the harness starts and not weeks later when the hook silently never fires.

`emit(event, ...)` calls every subscriber in order. A subscriber that returns nothing is an observer. A subscriber that returns a `Block` has objected, and the action is stopped.

The eight events mark every joint of the loop:

| Event | Fires | Who listens |
| --- | --- | --- |
| `turn_start` | A customer message arrives | The trace; the lookup-in-advance step from Week 7 |
| `before_model` | Just before a model call | |
| `after_model` | The model has replied | The trace |
| `before_tool` | A tool is about to run | **The permission gate.** It may return a `Block` |
| `after_tool` | A tool has run | The trace |
| `before_reply` | A candidate reply exists | The trace. Your own checks may return a `Block` |
| `turn_end` | The turn is over | The trace |
| `halt` | The harness stopped the turn | The trace |

The whole wiring of the harness is a few lines in its constructor:

<!-- check: project/sahayak/agent.py -->
```python
        self.hooks = Hooks()
        if self.config.gates:
            self.hooks.on("before_tool", permission_hook(approver))
        if tracer:
            tracer.attach(self.hooks)
        if self.config.prefetch:
            self.hooks.on("turn_start", self._prefetch)
```

Yesterday's entire permission system is attached by the second line. Switching gates off for an experiment is a configuration flag, not an edit. Next week's tracing attaches with one line and adds nothing to the loop.

### What hooks are good for

A hook is the right tool when you want something to happen at a known moment **every time, with certainty**. That is the difference from a prompt instruction, and it is worth stating plainly:

| You want | In the prompt | As a hook |
| --- | --- | --- |
| Every money action recorded in an audit file | "Always log refunds" (the model has no way to do it, and may forget) | An `after_tool` hook that appends to a file |
| No refunds outside office hours | "Do not refund at night" | A `before_tool` hook that checks the clock |
| Phone numbers removed from tool results | "Never repeat phone numbers" | An `after_tool` step that redacts them before the model sees them |
| A reply held until a check passes | "Double-check your answer" | A `before_reply` hook that returns a `Block` |

A prompt asks. A hook guarantees.

### Hooks in the tools you use

Claude Code exposes the same idea to its users under the same name. You can register a shell command to run at events such as before a tool is used, after a tool is used, or when the agent is about to stop. A hook that runs before a tool can block it. A hook that runs when the agent wants to finish can refuse to let it finish.

The study guide this course draws on turns that last capability into an exercise: add one hook that runs your tests, and hold the agent's turn until they pass. An agent told "make sure the tests pass" will usually run them. An agent whose stop hook runs the tests *cannot* finish while they fail. The same distinction, in a different product. Tomorrow you build the equivalent for Sahayak: a reply is not sent until its checks pass.

## Practice

### 1. Pull the switch (20 minutes)

Open two terminals in `project/`. In the first, start a chat and send a message that needs a few steps:

```bash
python -m sahayak chat --preset week6 --customer C-101
```

In the second, while the model is working:

```bash
python -m sahayak stop "drill: testing the kill switch"
```

What does the customer see? Check `python -m sahayak state`: was any handover created? Try to send another message in the first terminal. Then:

```bash
cat .sahayak/STOP
python -m sahayak go
```

Time yourself. From deciding to stop, how many seconds until the agent was stopped? That number is your equivalent of Knight Capital's forty-five minutes.

### 2. Rewrite the hook bus (20 minutes)

Delete the bodies of `Hooks.on` and `Hooks.emit` in `sahayak/hooks.py` and write them again. Run the whole test suite, because everything depends on it:

```bash
python -m unittest discover -s tests
```

### 3. Write three hooks (40 minutes)

Write each as a function, and attach it to a harness in a scratch script with `harness.hooks.on(...)`. Test each with `ScriptedModel`.

**An audit log.** After every tool whose risk is `write` or `money`, append one JSON line to `audit.jsonl` in the working directory: the time, the customer, the tool, the arguments and the outcome. Look at how the tracer's `after_tool` subscriber receives its arguments in `sahayak/trace.py` to see what is available.

**An office-hours gate.** Before any `money` tool, return a `Block` if the hour is outside 9 to 18. Give it a clock function as a parameter so that you can test both cases. Decide what the payload should tell the model to say to the customer.

**A capability switch.** A `before_tool` hook that blocks any tool whose name appears in a file `disabled_tools.txt` in the working directory. You have just built the "one capability" switch from the table above: a tool can now be disabled across all running conversations by adding a line to a file.

For each, state in one sentence why a line in the prompt could not do the same job.

### 4. Order matters (10 minutes)

`emit` stops at the first `Block`. Register your office-hours gate *before* the permission gate and then *after* it, and script a refund request that both would refuse. Which reason does the model receive in each case? When two gates would both refuse, which reason is more useful to the customer? Decide on an order and note why.

### 5. A hook for your own coding agent (optional, 15 minutes)

If your coding agent supports hooks, add one to your working copy that runs `python -m unittest discover -s tests` when the agent is about to finish, and blocks completion if the tests fail. Ask the agent to make a change that breaks a test, and watch what happens.

## Check yourself

1. What did Knight Capital lack, and why did seeing the problem not help?
2. Name four properties of a good kill switch.
3. Why is the kill switch checked before tool calls as well as before model calls?
4. Why does a kill-switch halt not hand the conversation to a human, when every other halt does?
5. What are the two things a hook subscriber can do?
6. Give one thing a hook can guarantee that a prompt instruction cannot, and say why.

<details>
<summary>Answers</summary>

1. A quick, rehearsed way to stop the system. They knew within minutes that something was wrong, but had to work out a fix under pressure while the losses grew.
2. Any four of: outside the agent's reach, checked constantly, simple to use, usable by whoever is on duty, stops without diagnosing, and tested.
3. The switch may be engaged while a model call is in flight. Checking again before the tool runs ensures no action starts after it was thrown.
4. The switch is thrown when the agent may be misbehaving. Letting it create tickets and notes on the way out would add to the damage.
5. Observe, by returning nothing, or object, by returning a `Block` that stops the action.
6. For example, that every refund is written to an audit file. A hook runs in code at that moment every time. A prompt instruction depends on the model remembering and having the means.

</details>

## Done when

- [ ] You have stopped a running conversation with the kill switch and timed how long it took
- [ ] Your own hook bus passes the full test suite
- [ ] You have written and tested an audit log, an office-hours gate and a capability switch
