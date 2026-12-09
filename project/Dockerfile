# Sahayak in a container. Build from the project/ folder:
#
#   docker build -t sahayak .
#
# and run it with the flags shown in docs/week-5/day-5.md.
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
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

ENTRYPOINT ["python", "-m", "sahayak"]
CMD ["chat"]
