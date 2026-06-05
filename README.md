# resume-mcp

MCP server that exposes a job-applicant's profile, resume sections, application
tracker, and past-answer store as tools an agent can call. Designed to be
the reusable brain of a browser-extension-driven resume auto-fill system.

## Install

```bash
uv sync
```

## Run (stdio, for MCP clients)

```bash
uv run resume-mcp
```

## Configure

`~/.resume-agent/config.json`:

```json
{
  "profile_path": "/abs/path/to/profile.json",
  "resume_tex_path": "/abs/path/to/master.tex",
  "templates_dir": "/abs/path/to/templates",
  "data_dir": "/abs/path/to/data",
  "output_dir": "/abs/path/to/output"
}
```

Env overrides: `RESUME_PROFILE_PATH`, `RESUME_TEX_PATH`, `RESUME_TEMPLATES_DIR`,
`RESUME_DATA_DIR`, `RESUME_OUTPUT_DIR`, `RESUME_CONFIG_PATH`.

## Tools

| Tool | Kind | Purpose |
|---|---|---|
| `get_profile` | read | Full profile JSON |
| `get_resume_sections` | read | Section text from `master.tex` (`% BEGIN:<x>` markers) |
| `list_templates` | read | Available resume templates |
| `get_template` | read | Template tex + section markers + placeholders |
| `match_field` | lookup | Form-field label → profile value (fuzzy, deterministic) |
| `get_past_answer` | lookup | Find previous similar question's answer |
| `tailor_resume` | side-effect | Write tex + compile via pdflatex → PDF path |
| `save_application` | side-effect | Log application to tracker |
| `save_answer` | side-effect | Persist a drafted answer for future reuse |
| `list_applications` | read | Filter past applications |

Free-text generation (drafting bullets, screener answers) is left to the
calling agent — these tools provide context and persistence only.

## Test

```bash
uv run pytest
```
