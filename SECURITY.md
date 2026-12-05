# Security

## Report a problem

Open a private security advisory: https://github.com/VortiMedia/council/security/advisories/new

Do not put the details in a public issue. There is no promise of a response time.

## What writes where

| Part | What it does |
|---|---|
| `scripts/install.sh` | Makes or removes symbolic links to `skills/council`, in `~/.claude/skills` and `~/.agents/skills`. It overwrites nothing and never touches the seats file or the receipts. |
| `council.py` | Writes one receipt, a JSON file, in the receipts folder (`COUNCIL_RECEIPTS_DIR`, default `~/.council/receipts`) for each run. If it cannot, the verdict is still printed. It reads the seats file and the question, context and options files you name. |
| `seats.py` | Runs each seat's command, in an empty temporary folder that it deletes after the call. |
| The skill itself | The skill tells the agent how to write the question and report the verdict. These are instructions to the agent, not locks. |

## No network from the scripts

No script in this repository makes a network call itself. The seat commands do. Each is a model CLI or a script you chose, and it talks to its provider with the sign-in you gave it.

## Your prompt leaves the machine

The question and the context you write are sent to every seat's provider. With no options, each seat's answer is also sent to the other seats' providers, to be ranked. Do not put in a council anything you would not send to all of them. A `{prompt}` placeholder puts the whole prompt in the command's arguments, where other users of the machine may see it in the process list. Use `stdin` or `{prompt_file}` to avoid that.

## Receipts are plain text

Each receipt holds the question, the context, every option or answer, and every seat's reason, in plain text on disk. They are not encrypted and not deleted. Delete the folder when you no longer want them, and do not point `COUNCIL_RECEIPTS_DIR` at a folder other people can read.

## The seats file is trusted input

The seats file names programs, and council runs them with your permissions. Whoever can write `~/.council/seats.json` (or the file `COUNCIL_SEATS_FILE` points to) can run any program as you. Do not point it at a folder that other people can write, and read a seats file before you copy one from someone else.

The example seats turn off tools, web and memory with each CLI's own flags. Those flags are the CLI's, not council's, and a CLI can change what they do.
