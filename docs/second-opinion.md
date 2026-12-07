# The second opinion

    uv run developer second-opinion --diff <file|-> [--plan <file>] [--prompts <dir-or-file>]... \
      [--provider gemini|openai] [--model <id>] [--out <file>]

It sends a diff, its plan and a target's review prompts, such as a target's own
prompt files, to a model outside the Anthropic family and prints its findings as JSON:
`{provider, model, ran, reason?, findings: [{severity, file, line, claim, evidence}]}`, with
severity `must-fix`, `should-fix` or `note` and `line` null when none applies. A directory given to
`--prompts` is read for `.md`, `.txt`, `.yaml` and `.yml` files, dot entries skipped. The diff is cut
at 200,000 characters, the plan at 40,000 and the prompts at 120,000, each at a line break with a
note in the prompt and on stderr. A request times out after 180 seconds, and a 429 or 5xx is retried
once after its `Retry-After`, capped at 30 seconds, or 2 seconds without one. Exit 0 is a run, 1 a
provider failure or a response that does not parse, with the HTTP status and the provider's message
in `reason`, 2 a usage error or an unreadable input, and 3 no key file. The same JSON goes to stdout and to `--out`.

Prompt files are named in the request relative to the `--prompts` path given, so no local path goes with them.

The key file is looked for first, so a run without one exits 3 before it reads anything. Inputs carrying a token, a private key, a session link or this account's home path exit 4
with `ran: false`, and nothing is sent.
The key is read from `~/.config/developercrew/GEMINI_API_KEY` or `OPENAI_API_KEY` when the
request is built, and goes only into the header the provider requires; it is never taken from argv
or the environment, and any echo of it in a provider's error message is replaced with
`[redacted]`. A key file readable by group or others draws a warning. Without `--provider`, the
first key file that exists is used, Gemini before OpenAI. No key has been issued, so today every run
exits 3 with `ran: false` and `reason: "no key file for gemini or openai"`, or `"no key file for
<provider>"` when one is named. The owner enables it by writing the key to that file and running
`chmod 600` on it; nothing else changes.

`CREW_SECOND_OPINION_BASE_URL` replaces the provider's origin, for the tests' local stub only.
Checked against the providers' documentation on 2026-10-05: Gemini's `models.generateContent` at
`/v1beta/models/<model>:generateContent` with the `x-goog-api-key` header,
`generationConfig.responseMimeType` and `responseJsonSchema`, the text at
`candidates[].content.parts[].text`, and `gemini-3.8-flash` listed as its newest stable model;
OpenAI's `/v1/responses` with a bearer token, `text.format` of type `json_schema` with `strict`, the
text in `output[]` messages' `output_text` parts, and `gpt-6-astra` the model it recommends for
reasoning and coding. Assumed and not checked: both error bodies carrying `error.message`, Gemini
accepting this schema under `responseJsonSchema`, and either default model's quality on review.
Neither provider has been called; the tests run against a local stub.
