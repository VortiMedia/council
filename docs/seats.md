# The seats file

One JSON object with a `seats` object. The key of each seat is its name: 1 to 40 letters, digits, `_`, `.` or `-`. A council has 2 to 26 seats, and the order of the seats in the file is the order used for the rotation.

```json
{
  "seats": {
    "claude": {
      "command": ["claude", "-p", "--model", "{model}", "--tools", "", "--setting-sources", "", "--strict-mcp-config", "--system-prompt", "You are one seat on a council. You have no tools. Answer the prompt with one JSON object and nothing else."],
      "stdin": true,
      "models": ["claude-sonnet-5-5", "claude-haiku-5-5"]
    },
    "grok": {
      "command": ["grok", "--prompt-file", "{prompt_file}", "-m", "{model}", "--disable-web-search", "--no-memory", "--no-subagents", "--max-turns", "1"],
      "models": ["grok-4.7-build-fast", "grok-4.7"]
    }
  }
}
```

| Field | Meaning |
|---|---|
| `command` | The program and its arguments, as a list. The first item is the program (`~` is expanded). Nothing goes through a shell |
| `models` | One or more model names. They are asked in this order: the next only when the one before failed or returned a refused ballot |
| `stdin` | `true` when the program reads the prompt on standard input. Default `false` |

The prompt must reach the command one way. Either `"stdin": true`, or `{prompt}` or `{prompt_file}` appears in `command`. Not both, and not neither. The loader refuses the file and says which seat is wrong.

These five placeholders are filled in for each call, in every item of `command`:

| Placeholder | Filled with |
|---|---|
| `{model}` | The model name from `models` |
| `{prompt}` | The whole prompt, as text |
| `{prompt_file}` | The path of a file that holds the prompt |
| `{answer_file}` | The path of a file the program may write its answer to |
| `{timeout}` | The call's time limit in seconds |

The answer is read from `{answer_file}` when the program wrote one, otherwise from standard output. council takes the first JSON object it finds in that text, so a code fence or a sentence around it is fine. A call that exits nonzero, or has no JSON, counts as a failed model.

**To add a seat for another CLI**, find the flags that make it read a prompt, answer once, use no tools and exit. Then write the entry:

1. Pick how the prompt arrives: `stdin`, `{prompt}` or `{prompt_file}`.
2. Put `{model}` where the CLI takes a model name, and list the names in `models`.
3. Turn off tools, web and memory if the CLI has flags for that. The seat should judge only the text it is given.
4. Run `council.py --check`. Every model should print `"ok": true`.

**To add a seat that calls an API**, write a script that reads the prompt, calls the API and prints one JSON object. Then point a seat at it:

```json
"api": {
  "command": ["~/bin/ask_api.py", "--model", "{model}"],
  "stdin": true,
  "models": ["some-model"]
}
```

`~/bin/ask_api.py` is yours to write, and it must be executable. The `~` in the first item is expanded. One inside a later argument is not. The program runs in an empty folder, with your normal environment.

A file with the wrong shape is refused with exit code 2 and a message that names the seat. The example file's command lines follow the current flags of four CLIs, and a CLI can change a flag. When one does, `--check` is how you find out.
