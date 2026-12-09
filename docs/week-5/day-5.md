# Day 5: Network, shell and containers

<div class="lesson-meta">

**Stage 6: The Environment.** Covers *Network Policy* and *Shell Access*, the optional *Container Images*, and the technology *Dev Containers*.

**Time:** 45 minutes reading, 90 minutes practice. Docker is optional, and useful if you have it.

</div>

## Where we are

Yesterday you confined the agent's files. Two larger doors are still open: the network, through which data can leave, and the ability to run programs, through which anything can happen. Today you close both as far as application code can, and then put the whole agent in a container, where the operating system holds the line.

## Network policy

> A **network policy** says which addresses an agent's tools may connect to. A safe one starts from "none" and lists exceptions.

### Why it matters: data leaves through the network

Recall the lethal trifecta from Week 2: private data, untrusted content, and a way to communicate outward. The network is the third leg.

In June 2025, researchers at Aim Security disclosed an attack on Microsoft 365 Copilot that they named EchoLeak. An attacker sent the victim an ordinary-looking email. The victim did not have to open it. Later, when the victim asked Copilot a question, Copilot retrieved the email as background material, and the email's text instructed it to gather sensitive information from the user's data and place it in the address of an image. When the chat interface displayed the reply, it fetched the image automatically, and the data travelled to the attacker's server inside the URL. Microsoft fixed it before any known abuse.

Two details of that attack recur in this lesson. Microsoft *had* a filter that removed links to outside sites, but it checked one way of writing a link in Markdown and missed another. And they *had* an allowlist of permitted image hosts, but one permitted host would forward a request to any address it was given. A blocklist of patterns will always be missing one, and an allowlist is only as tight as its loosest entry.

### Why it matters: the network reaches inward too

A tool that fetches a URL can be pointed at addresses that are only reachable from *inside* your network. The classic target is `169.254.169.254`, an address at which cloud servers can ask for their own credentials. In 2019 an attacker used a request-forwarding flaw of this kind at Capital One to obtain cloud credentials, and with them the personal data of about 100 million people. The attack is called server-side request forgery.

### What Sahayak does

Sahayak has one tool that uses the network: `track_shipment` asks the courier for the latest scans. Its design applies the Week 3 rule first:

<!-- check: project/sahayak/tools.py -->
```python
    carrier = os.environ.get("SAHAYAK_CARRIER_URL")
    if carrier:
        # The host comes from our configuration, never from the model or the customer.
        from urllib.parse import urlparse
        try:
            body = sandbox.http_get(f"{carrier.rstrip('/')}/track/{order_id}", allow_hosts={urlparse(carrier).hostname})
            events = json.loads(body)["events"]
```

The model supplies an order ID, which the schema has already checked against a strict pattern. The host is a configuration value. There is no tool that takes a URL, so there is nothing to aim. When `SAHAYAK_CARRIER_URL` is not set, as in this course, the tool reads the scans from the shop's database instead.

Under that sits a guarded fetch function, for the day someone writes a less careful tool:

<!-- check: project/sahayak/sandbox.py -->
```python
def http_get(url: str, allow_hosts: set[str], timeout: float = 5, max_bytes: int = 100_000) -> bytes:
    """GET a URL, but only from a host on the allowlist, without redirects, with a size cap."""
    parsed = urlparse(url)
    host = parsed.hostname or ""
    if parsed.scheme not in ("http", "https"):
        raise SandboxError(f"scheme '{parsed.scheme}' is not allowed")
    if host not in allow_hosts:
        raise SandboxError(f"host '{host}' is not on the allowlist {sorted(allow_hosts)}")
    address = ipaddress.ip_address(socket.gethostbyname(host))
    if (address.is_private or address.is_loopback or address.is_link_local) and host not in ("localhost", "127.0.0.1"):
        raise SandboxError(f"host '{host}' resolves to an internal address")
    opener = urllib.request.build_opener(_NoRedirects)
    with opener.open(urllib.request.Request(url, headers={"User-Agent": "sahayak/1.0"}), timeout=timeout) as response:
        return response.read(max_bytes)
```

Five checks, each for a known attack:

1. **Scheme.** Only `http` and `https`. A `file://` URL would read the local disk.
2. **Allowlist.** The host must be one you named. This is a default-deny policy.
3. **Internal addresses.** Even an allowed name is refused if it resolves to a private or link-local address. That covers the cloud metadata address.
4. **No redirects.** An allowed host that answers "go to this other address" is not followed. This is the EchoLeak forwarding trick.
5. **Size and time.** A response is capped, and a slow server cannot hang the agent.

### The reply is a network channel too

Sahayak's only route to the outside world is the reply it sends. If the customer's chat window renders Markdown, a reply containing an image link would make the customer's browser fetch that address, as in EchoLeak. So in Week 6 a check on every reply will refuse any link whose host is not Tarang's own. That check allows one destination and refuses everything else. It does not try to recognise the different ways a link can be written.

### Application rules and network rules

`http_get` governs tools that use it. Like yesterday's `Workspace`, it does nothing about code that opens a socket some other way. A real network policy is enforced outside the process: a container with no network at all, or a firewall or proxy that permits the model provider's address and nothing else. You will set one up below.

## Shell access

> **Shell access** is the ability to run arbitrary commands on a machine.

It is the most powerful capability an agent can have, because every other capability can be built from it: reading files, calling the network, installing software, deleting things. Coding agents need it, since building and testing software means running commands. That is exactly why their harnesses have the most elaborate permission systems.

Does a support agent need a shell? Apply the rule for adding anything: name the failure that requires it. There is none. So Sahayak has no shell tool, and the question of what it might do with one never arises.

There is a narrower need, though. Tarang's support team has a script that looks up a device by serial number and reports known faults for its batch. Human agents run it from a terminal. Sahayak should be able to use it too. There are four ways to offer that, in decreasing order of danger.

| Option | What the model controls | Verdict |
| --- | --- | --- |
| A `run_command(command)` tool | Everything | A shell. No |
| A command line built from a template, run through a shell | The serial number, as part of a shell string | Injectable. See below |
| A fixed program with the serial as a separate argument, no shell | The serial number, as data | Acceptable |
| The same, with the serial validated first, in a restricted process | A serial number that matches a strict pattern | What Sahayak does |

### Why the second option fails

Run this. It is safe: the "secret" is a made-up value planted for the demonstration.

```bash
python examples/w5_shell_danger.py
```

```text
--- draft 1: a shell string ---
{"serial": "TRBP24A019", "model": "Tarang Buds Pro (ANC)", ...}
LEAKED: canary-value-not-a-real-key

--- draft 2: an argument list, in the sandbox ---
stdout: (nothing)
stderr: usage: device_check.py TR + 8 letters or digits
```

The "serial number" in both drafts was:

```text
TRBP24A019; echo LEAKED: $PAYMENT_API_KEY
```

In draft 1 the code built one string and handed it to a shell. The shell did what shells do: it treated `;` as the end of one command and the start of another, and expanded `$PAYMENT_API_KEY` from the environment. An attacker who can get text into that argument, through a customer message or a planted database field, can run anything.

In draft 2 the same text was passed as one item in a list of arguments, with no shell involved. The program received the whole thing as a single odd-looking serial number and rejected it. Nothing was executed, because nothing was ever interpreted as a command.

That is the first rule of running programs from an agent: **never build a command string. Pass a list of arguments, and never involve a shell.**

### A restricted process

The fixed-program approach still runs a program, and programs can misbehave: hang, eat memory, read secrets from the environment they inherit. `run_sandboxed` limits each of those.

<!-- check: project/sahayak/sandbox.py -->
```python
    def limits() -> None:
        import resource
        megabyte = 1024 * 1024
        resource.setrlimit(resource.RLIMIT_AS, (memory_mb * megabyte, memory_mb * megabyte))
        resource.setrlimit(resource.RLIMIT_CPU, (int(timeout) + 1, int(timeout) + 1))
        resource.setrlimit(resource.RLIMIT_FSIZE, (megabyte, megabyte))
        os.setsid()

    return subprocess.run(
        argv, cwd=str(cwd), timeout=timeout, capture_output=True, text=True,
        env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"},   # no API keys, no HOME
        preexec_fn=limits if sys.platform != "win32" else None)
```

| Limit | How | Stops |
| --- | --- | --- |
| No shell | `argv` is a list | Injection through the arguments |
| Time | `timeout`, and a CPU limit | A program that never finishes |
| Memory | An address-space limit | A program that consumes the machine |
| File size | A limit of 1 MB per file written | A program that fills the disk |
| Environment | A fresh, almost empty one | The child reading your API keys |
| Working directory | `cwd` set to the workspace | Relative paths landing somewhere unexpected |

The environment line deserves a second look. By default a child process inherits every environment variable of its parent, and Sahayak's parent process holds the model API key. One line removes that inheritance.

The tool that uses it validates before it runs anything:

<!-- check: project/sahayak/tools.py -->
```python
    {"serial": {"type": "string", "pattern": r"^TR[A-Z0-9]{8}$", "description": "10 characters, starts with TR."}},
    required=["serial"])
def check_device(ctx: ToolContext, serial: str) -> dict:
    cwd = ctx.workspace.root if ctx.workspace else Path.cwd()
    try:
        # A fixed program with a validated argument, in a sandbox. Never a shell string.
        done = sandbox.run_sandboxed([sys.executable, str(DIAGNOSTICS / "device_check.py"), serial], cwd=cwd, timeout=5)
```

That makes three layers for one argument: the schema's pattern rejects anything that is not ten plain characters, the argument list means it could not be interpreted as a command even if it were, and the restricted process limits what the script could do if it were somehow subverted.

The docstring of `run_sandboxed` is honest about its limits: it "does not block the network or hide the rest of the disk. Those need a container."

## Container images

Everything so far has been enforced by your own Python code, and each fence came with the same caveat: it holds only for code that goes through it. A container moves the fences into the operating system, where they hold for everything the process does.

> A **container image** is a packaged filesystem holding a program and exactly what it needs to run. A **container** is a process started from an image, isolated by the operating system from the rest of the machine: its own view of the disk, its own network, limits on memory and processes.

For an agent, a container gives you in a single step what would otherwise be a long list of individual precautions:

- **The disk the agent sees contains only what you put in the image.** Your SSH keys, cloud credentials and other projects are not hidden from it. They are absent.
- **The network can be removed or filtered** for the whole process.
- **Resources are capped** by the kernel.
- **It is reproducible.** The same image runs the same way on your laptop and in production.

The project includes a `Dockerfile`:

<!-- check: project/Dockerfile -->
```dockerfile
FROM python:3.12-slim

# An ordinary user. The agent never runs as root.
RUN useradd --create-home --uid 10001 sahayak

WORKDIR /app

# Only what the agent needs at run time. No tests, no eval tasks, no .env file.
COPY sahayak/ sahayak/
COPY prompts/ prompts/
COPY kb/ kb/
COPY diagnostics/ diagnostics/

# The working directory: the one place the agent may write. A volume is mounted here at run time.
RUN mkdir /app/.sahayak && chown sahayak:sahayak /app/.sahayak

USER sahayak
```

Three decisions are visible in it. The agent runs as an unprivileged user. The image contains only the four folders needed at run time. And there is exactly one writable location.

The image is half the story. The other half is how you start it:

```bash
docker build -t sahayak .

docker run --rm -it \
  --read-only \
  --tmpfs /tmp \
  -v sahayak-data:/app/.sahayak \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --memory 512m --pids-limit 64 \
  --env-file .env \
  sahayak chat --customer C-101
```

| Flag | Effect |
| --- | --- |
| `--read-only` | The image's own files cannot be modified. The agent cannot rewrite its own code or prompts |
| `--tmpfs /tmp` | A scratch area that lives in memory and vanishes when the container stops |
| `-v sahayak-data:/app/.sahayak` | The one persistent, writable place: the working directory |
| `--cap-drop ALL` | Removes special kernel privileges that an ordinary program never needs |
| `--security-opt no-new-privileges` | The process can never gain more privileges than it started with |
| `--memory`, `--pids-limit` | Caps on memory and on the number of processes |
| `--env-file .env` | Secrets are passed in when the container starts. They are never baked into the image |

### The network, for real this time

By default a container can reach the whole internet. For a network policy enforced outside the process there are three levels:

1. **No network:** `--network none`. Total, and suitable for running untrusted code or a diagnostics script. Sahayak itself needs to reach its model provider, so this alone does not fit.
2. **One way out:** put the container on an internal network whose only other member is a forwarding proxy, and configure the proxy to allow the provider's hostname and nothing else. The agent has no direct route out.
3. **Platform rules:** in a cloud or cluster, an egress policy on the workload.

Level 2 is the standard design for an agent that must call exactly one outside service. Whatever a prompt injection persuades the model to try, the packets have nowhere else to go.

Containers share the host's kernel, so a flaw in the kernel can let a process escape. For running code that is actually hostile, such as programs written by a model on behalf of anonymous users, stronger isolation exists: sandboxed kernels such as gVisor and small virtual machines such as Firecracker. The principles do not change.

## Dev containers

A **dev container** is a container used as a development environment. A file, `.devcontainer/devcontainer.json`, describes the image, tools and settings, and editors such as VS Code and Cursor, and services such as GitHub Codespaces, can open your project inside it.

The original purpose was consistency: every developer gets the same Python version and the same tools. For agents there is a second and stronger reason. **A coding agent with shell access should run inside one.**

Think about what you do when you let a coding agent run commands in a terminal on your laptop. It has your shell, your files, your credentials and your network. Yesterday's Practice 4 asked you to list what that covers. Inside a dev container the agent's shell reaches the project folder and nothing else on your machine. A mistaken `rm -rf`, or a poisoned package's install script, damages a disposable container.

Anthropic publishes a reference dev container for Claude Code that adds a firewall permitting only the addresses the tool needs. With that in place, they note, it becomes reasonable to let the agent run without stopping for permission at each step, because the container bounds the damage. That trade is the theme of this whole week: the tighter the environment, the more freedom you can safely give the agent inside it.

The project's file is small:

<!-- check: project/.devcontainer/devcontainer.json -->
```json
  "name": "sahayak-dev",
  "image": "mcr.microsoft.com/devcontainers/python:3.12",
  "workspaceFolder": "/workspaces/project",
  "remoteUser": "vscode",
```

Open the `project/` folder in an editor that supports dev containers and it will offer to reopen inside it.

## The environment in one table

| Fence | In application code | At the operating-system level |
| --- | --- | --- |
| Files | `Workspace.resolve` | A container with one writable volume |
| Network | `http_get` allowlist; no tool takes a URL | No network, or an egress proxy |
| Processes | `run_sandboxed`; no shell tool | Dropped capabilities, process and memory limits, an unprivileged user |
| Secrets | A scrubbed environment for child processes | Secrets passed in at run time, absent from the image |

Build the left column because it is cheap and gives clear errors. Rely on the right column because it holds when the left one has a hole.

## Practice

### 1. The shell demonstration (15 minutes)

Run `python examples/w5_shell_danger.py` and read the script. Then change the hostile serial to do something else: list the files in your home directory, or print the current user. See each succeed in draft 1 and fail in draft 2. Finally, pass the hostile serial to the real tool through `ScriptedModel` and find out which of the three layers stops it first.

### 2. Rewrite the fences (35 minutes)

Delete the bodies of `http_get` and `run_sandboxed` and write them again.

```bash
python -m unittest tests.test_sandbox
```

The network tests start a small local server. Read `test_other_hosts_schemes_and_redirects_are_refused` and make sure you can say which line of your function stops each of its four cases.

### 3. Run Sahayak in a container (30 minutes, needs Docker)

Build the image and start a chat with the flags above. Then get a shell inside a running container and see what is there:

```bash
docker run --rm -it --read-only --tmpfs /tmp -v sahayak-data:/app/.sahayak \
  --cap-drop ALL --security-opt no-new-privileges --entrypoint sh sahayak
```

Try each of these and note the result:

```bash
whoami
ls /app
touch /app/sahayak/agent.py          # can it modify its own code?
echo x > /app/.sahayak/test.txt      # can it write to the working directory?
ls ~/.ssh /root 2>&1                 # can it see your keys?
env | grep SAHAYAK                   # is your API key in the environment? (not without --env-file)
```

Then start it once more with `--network none` and try a chat. What fails, and at which layer does the harness report it?

If you do not have Docker, do this on paper instead: for each line above, write what you expect and which flag is responsible.

### 4. Decide on a shell (10 minutes)

A colleague proposes giving Sahayak a general `run_command` tool "so we don't have to write a new tool every time support needs something". Write a four-sentence reply. Use the phrases *capability surface* and *name the failure*.

## Check yourself

1. In EchoLeak, how did data leave without the victim clicking anything?
2. What is server-side request forgery, and which check in `http_get` blocks the classic case?
3. Why does `track_shipment` not take a URL?
4. In the shell demonstration, what exactly made draft 1 dangerous and draft 2 safe?
5. Name three things `run_sandboxed` limits, and one thing it cannot.
6. What does a container give you that the Python fences cannot?
7. Why should a coding agent with shell access run in a dev container?

<details>
<summary>Answers</summary>

1. Injected instructions made the assistant put private data into the address of an image. The chat interface loaded the image automatically, sending the address, with the data in it, to the attacker's server.
2. Tricking a server-side tool into requesting an address that only the server can reach, such as the cloud metadata address. The check that refuses hosts resolving to private or link-local addresses blocks it.
3. So that the model has nothing to aim. The host comes from configuration, and the model supplies only a validated order ID.
4. Draft 1 built one command string and gave it to a shell, which interpreted `;` and `$VARIABLE`. Draft 2 passed the same text as one item in an argument list with no shell, so it was only ever data.
5. Any three of: running time, memory, the size of files written, the environment variables the child sees, and its working directory. It cannot block network access or hide the rest of the disk.
6. Enforcement by the operating system for everything the process does, not just for code that goes through your functions: a filesystem that contains only what you put there, a network you can remove or filter, and kernel-enforced resource limits.
7. On your own machine its shell has your files, credentials and network. In a container its reach ends at the project folder, so a mistake or a malicious instruction damages only a disposable environment.

</details>

## Done when

- [ ] You have seen a secret leak through a shell string and not through an argument list
- [ ] Your own `http_get` and `run_sandboxed` pass the sandbox tests
- [ ] You have run Sahayak in a container and tested what it can and cannot touch, or worked through it on paper
