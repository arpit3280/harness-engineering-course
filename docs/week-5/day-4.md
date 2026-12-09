# Day 4: Filesystem scope and working directory

<div class="lesson-meta">

**Stage 6: The Environment.** Covers *Sandboxing*, *Filesystem Scope* and *Working Dir*.

**Time:** 35 minutes reading, 90 minutes practice.

</div>

## Where we are

For three days you have limited what the loop does over time. Today and tomorrow you limit what the agent's tools can reach in space: which files, which network addresses, which processes. Together these make up the environment.

## What the environment is

A model produces text. Tools turn some of that text into actions, and actions happen *somewhere*: on a machine with a disk, a network connection, environment variables holding API keys, and other programs.

> The **environment** is everything an agent's tools can touch while they run: the filesystem, the network, processes, and the secrets within reach.

> **Sandboxing** is restricting the environment so that the tools can reach only what the task needs, whatever the model asks for.

This is the capability surface from Week 1, seen from underneath. In Week 3 you narrowed the surface by designing tools carefully: no customer ID parameter, no amount parameter. That protects against the model misusing a tool as designed. A sandbox protects against the tool doing something it was *not* designed for: reading a file outside its folder because a path contained `../`, or reaching an internal address because a URL pointed there.

The two layers answer different questions. Tool design asks: "what should this tool be able to do?" The sandbox asks: "if the tool has a bug, or is tricked, what is the most it can reach?"

### Who are you defending against?

It helps to write the threats down. For Sahayak:

| Source | How it reaches a tool | Example |
| --- | --- | --- |
| A hostile customer | Text in a message that the model passes into a tool argument | "My order ID is `../../.env`" |
| Poisoned data | Text in a database field or document that the model reads and acts on | The planted note in TA-1011 |
| The model's own mistakes | A wrong or invented argument | A file name that happens to be a path |
| Your own bugs | A tool that builds a path or URL carelessly | String-joining a file name onto a folder |

In none of these do you need to imagine a brilliant attacker. Most sandbox escapes are ordinary input meeting a careless line of code.

## Working directory

Start with the simplest idea, and the one with the most effect.

> A **working directory** is the single place where an agent keeps the files it creates and uses.

Sahayak's is `.sahayak/`, passed to the harness as `workdir`:

```text
.sahayak/
  shop.db              the shop's database (when you use the command line)
  spend.json           the wallet
  STOP                 the kill switch, when engaged (Week 6)
  sessions/            one checkpoint per session       (Day 3)
  memory/              one memory file per customer     (Week 4)
  handoffs/            one note per handover            (Week 4)
  traces/              one trace per session            (Week 7)
```

Giving the agent one directory, and deciding its layout yourself, has three benefits.

**Everything the agent wrote is in one place.** You can inspect it, back it up, or delete it with one command. During evals, each task gets a fresh temporary working directory, so no task can be affected by files another one left behind.

**Separation falls out of the layout.** Memory is one file per customer, named by customer ID. A session cannot open another customer's memory by accident, because the harness, not the model, builds the file name.

**There is an obvious boundary to enforce.** "Nothing outside this directory" is a rule you can check in code.

For coding agents the working directory is the repository checkout, and the same reasoning explains why careful setups give each agent its own copy of the repository. Two agents editing the same files get in each other's way. One working directory each, and they cannot.

## Filesystem scope

> **Filesystem scope** is the set of paths a tool is permitted to read or write, enforced at the moment of access.

The rule is "inside the working directory, and nowhere else". Enforcing it correctly is harder than it sounds. Here is the obvious implementation:

```python
def read(root: str, name: str) -> str:
    return open(root + "/" + name).read()        # do not do this
```

And here are four inputs that defeat it or its common "fixes".

| Input for `name` | What happens | Why |
| --- | --- | --- |
| `../../.env` | Reads your API keys | `..` walks up out of the root |
| `/etc/passwd` | Reads a system file | On many path-joining functions an absolute path replaces the root entirely |
| `notes.txt`, where `notes.txt` is a symbolic link to `/etc/passwd` | Reads a system file | The name is inside the root. The file it points to is not |
| `../ticket-other/secret.txt`, checked with `path.startswith(root)` | Reads another ticket's file | `/data/ticket-other` *starts with* `/data/ticket` |

The last two are subtle enough to have caught professionals. In 2025, researchers found both in the reference filesystem server published for the Model Context Protocol, which many agents used to read and write files. The server checked that a requested path was inside an allowed directory with a simple "starts with" comparison, so a directory named `/private/tmp/allow_dir_sensitive_credentials` passed as being inside `/private/tmp/allow_dir`. A second flaw in its handling of symbolic links allowed reads and writes anywhere on the system. Both were fixed. The lesson is that containment checks are easy to get almost right.

A correct check does two things in a particular order:

<!-- check: project/sahayak/sandbox.py -->
```python
class Workspace:
    """A directory the agent may read and write. Nothing outside it exists."""

    def __init__(self, root: str | Path):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def resolve(self, relative: str) -> Path:
        # resolve() follows symlinks and collapses "..", so the check below sees the real target
        target = (self.root / relative).resolve()
        if target != self.root and self.root not in target.parents:
            raise SandboxError(f"'{relative}' is outside the workspace")
        return target
```

**First, resolve.** `Path.resolve()` turns the path into its real, absolute form: every `..` is collapsed and every symbolic link is followed to its destination. After this step you are looking at where the access would actually land, not at what the string says.

**Then, compare as paths.** `self.root not in target.parents` asks whether the root is one of the target's actual parent directories. That is a comparison of path components, so `/data/ticket-other` is not inside `/data/ticket`, however the strings look.

Doing these in the other order, checking the string and then opening the file, is the classic mistake. The check passes on the name and the operating system then follows the link.

Every read and write goes through that one method:

<!-- check: project/sahayak/sandbox.py -->
```python
    def read(self, relative: str, max_bytes: int = 20_000) -> str:
        return self.resolve(relative).read_bytes()[:max_bytes].decode(errors="replace")

    def write(self, relative: str, text: str, max_bytes: int = 100_000) -> Path:
        if len(text.encode()) > max_bytes:
            raise SandboxError(f"refusing to write more than {max_bytes} bytes")
        target = self.resolve(relative)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)
        return target
```

Reads and writes are both capped in size. An agent that can write without limit can fill a disk, and one that reads a 2 GB log into its context has a different problem.

### The stronger move: do not accept a path at all

Look at how Sahayak's own tools use files. None of them takes a path from the model.

- The memory file's name is built from `ctx.customer_id`, which the harness supplies.
- The handoff note's name is built from the session ID.
- The MCP resource in Week 3 looked the document name up in a fixed set.

A path built by your code from values the model does not control cannot be traversed. That is the *bind* and *fix* moves from Week 1 applied to files. The `Workspace` check is the second layer, there for the day someone adds a tool that does take a file name, such as "read the attachment the customer uploaded".

Use both. Design the tool so that the question cannot arise, and enforce the boundary anyway.

## What a workspace does not do

`Workspace` confines the tools that use it. It does nothing about code that opens files some other way. A tool that calls `open()` directly, or starts a program, is not confined by a Python class. Real confinement of everything a process does needs the operating system: a container with only one directory mounted, or a user account with no permissions elsewhere. That is tomorrow.

This is a common shape in security work. An application-level check is cheap, gives good error messages, and catches honest mistakes. An operating-system boundary is what holds when the application-level check has a hole. You want both, and you should know which one you are relying on.

## Practice

### 1. Attack the naive version (20 minutes)

In a scratch file, write the naive `read(root, name)` from above. Create a folder `/tmp/ticket` with a harmless file in it, and a file `/tmp/secret.txt` next to it containing the words "api key". Then read the secret five ways:

1. With `..`
2. With an absolute path (use `os.path.join` in your naive function and see what it does with one)
3. Through a symbolic link that you create inside `/tmp/ticket`
4. Add a "fix" that checks `os.path.abspath(path).startswith(root)`, then create `/tmp/ticket-other/` and get into it
5. With `..` hidden in the middle of a longer path: `notes/../../secret.txt`

### 2. Rewrite the workspace (30 minutes)

Delete the bodies of `Workspace.resolve`, `read` and `write` in `sahayak/sandbox.py` and write them again.

```bash
python -m unittest tests.test_sandbox.WorkspaceTests
```

The tests are the five attacks. Before running them, predict which one your first attempt will fail.

### 3. Add a tool that takes a file name (30 minutes)

Suppose customers can upload a text file with their message, such as a screenshot transcript or an invoice, and it is saved to `attachments/<session id>/` in the working directory. Write a tool `read_attachment(name)` that returns the first 2,000 characters.

Decide, and write down:

1. Does the model supply the whole path or only a file name? What pattern should the schema enforce on it?
2. Where does the session ID in the path come from?
3. The contents of an uploaded file are written by the customer. What did Week 3 say about text like that reaching the model? How will you shape the result?

Test it with `ScriptedModel`, including a call with `name="../../spend.json"`.

### 4. Map your secrets (10 minutes)

List everything on your machine that Sahayak's process could read right now if a tool had a path bug: your `.env`, SSH keys, cloud credentials, browser profiles. This list is the reason for tomorrow's lesson. For a real deployment, the right length for it is zero.

## Check yourself

1. What is the difference between narrowing a tool's design and sandboxing it?
2. Give three benefits of a single working directory.
3. Why must a path be resolved *before* it is checked?
4. Why is `path.startswith(root)` not a safe containment check?
5. What is the stronger alternative to checking a path the model supplied?
6. What can the `Workspace` class not protect against?

<details>
<summary>Answers</summary>

1. Tool design limits what a tool is meant to do. A sandbox limits what it can reach even when it has a bug or is tricked.
2. Everything the agent wrote is in one inspectable place; separation between customers or tasks follows from the layout; and there is one clear boundary to enforce.
3. Resolving collapses `..` and follows symbolic links, showing where the access would really land. Checking the unresolved string approves a name and then the operating system follows it somewhere else.
4. It compares characters, not path components. A sibling directory whose name begins with the root's name passes the test.
5. Not accepting a path. The code builds the path from values the model does not control, or looks a name up in a fixed set.
6. Any file access that does not go through it, such as a tool calling `open()` directly or starting another program. Confining those needs an operating-system boundary.

</details>

## Done when

- [ ] You have read a "secret" file five ways through a naive function
- [ ] Your own `Workspace` passes the sandbox tests
- [ ] You have written `read_attachment` and seen it refuse a traversal
- [ ] You have a list of the secrets your agent's process can currently reach
