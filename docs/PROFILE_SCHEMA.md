# Profile Schema

Canonical contract: `schema/profile.schema.json`. Add
`"$schema": "../schema/profile.schema.json"` to your profile for IDE
validation. Set `RESUME_PROFILE_PATH` to your file, or let the MCP use
`~/.config/resume-mcp/profile.json`.

## Top-level fields

| Field | Type | Required |
|---|---|---|
| `schema_version` | const 1 | no |
| `identity` | object | yes |
| `contact` | object | yes |
| `experiences` | array<object> | no |
| `education` | array<object> | no |
| `certifications` | array<object> | no |
| `projects` | array<object> | no |
| `skills` | object | no |
| `skill_labels` | object | no |
| `publications` | array<any> | no |
| `awards` | array<any> | no |

### `identity`

| Field | Type | Required |
|---|---|---|
| `first_name` | string | yes |
| `last_name` | string | yes |
| `preferred_name` | string | null | no |
| `headline` | string | null | no |
| `summary` | string | null | no |
| `years_experience` | integer | null | no |

### `contact`

| Field | Type | Required |
|---|---|---|
| `email` | string | yes |
| `phone` | string | null | no |
| `phone_display` | string | null | no |
| `city` | string | null | no |
| `country` | string | null | no |
| `country_code` | string | null | no |
| `timezone` | string | null | no |
| `linkedin` | string | null | no |
| `github` | string | null | no |
| `website` | string | null | no |

### `experiences[]` (item)

| Field | Type | Required |
|---|---|---|
| `company` | string | yes |
| `role` | string | yes |
| `start` | string | yes |
| `end` | string | null | no |
| `current` | boolean | no |
| `location` | string | null | no |
| `company_url` | string | null | no |
| `tags` | array<string> | no |
| `bullets` | array<string> | no |

### `projects[]` (item)

| Field | Type | Required |
|---|---|---|
| `name` | string | no |
| `url` | string | null | no |
| `stack` | array<string> | no |
| `summary` | string | null | no |
| `tags` | array<string> | no |

## Skill labels

`skills` maps any category key to a list of strings. `skill_labels`
optionally maps a category key to a display name; otherwise the key is
humanized (e.g. `data_engineering` -> `Data Engineering`).

