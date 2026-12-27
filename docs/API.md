# API

The app's screens, the MCP server and your own scripts all use this API. A machine-readable list is at `/openapi.json` on a running server.

- Send and receive JSON. Sign in with `POST /auth/login` and send the token as `Authorization: Bearer <token>`. Every address needs it except those marked *open*.
- Errors look like `{"detail": "what went wrong"}`. 400: can't be done. 401: sign in. 404: not found, or not yours. 409: out of step. 422: wrong fields. 429: too many tries.
- Tokens last 7 days (`JOBAGENT_TOKEN_TTL_H`). Changing the password cancels them all.
- In the Fields column, `?` means optional.

## Account

| Method | Address | What it does | Fields |
|---|---|---|---|
| POST | `/auth/register` | Create an account. Returns a token (*open*) | `email`, `password` |
| POST | `/auth/login` | Sign in. Returns a token (*open*) | `email`, `password` |
| POST | `/me/password` | Change the password and cancel every token | `current_password`, `new_password` |
| GET | `/me/export` | Everything stored about you, without passwords or session data |  |
| DELETE | `/me` | Delete the account and everything in it | `password` |
| GET | `/me/audit` | Recent important actions on the account |  |

## Profile and resume

| Method | Address | What it does | Fields |
|---|---|---|---|
| GET | `/me/profile` | Your saved profile |  |
| PUT | `/me/profile` | Save the profile |  |
| POST | `/me/resume` | Upload a PDF or DOCX (multipart, 5 MB). Returns suggestions for the profile |  |
| GET | `/me/resumes` | Uploaded resumes |  |

## Jobs

| Method | Address | What it does | Fields |
|---|---|---|---|
| GET | `/me/search/preferences` | Search settings |  |
| PUT | `/me/search/preferences` | Save search settings | `titles`?, `location`?, `companies`?, `links`?, `min_salary`?, `salary_currency`?, `work_mode`? |
| GET | `/me/search/links` | Ready-made searches on other job boards |  |
| GET | `/me/stats` | Dashboard numbers and charts |  |
| GET | `/me/jobs` | Your matches. Filters: `q`, `min_score`, `remote`, `platform`, `status`, `source`, `level`, `job_type`, `work_mode`, `visa`, `location`, `skill`, `min_salary`, `currency`, `posted_days`. Also `sort` (score, newest, salary, company), `limit`, `offset` |  |
| POST | `/me/jobs/search` | Search all sources. `?q=robotics` searches for a word, otherwise your job titles are used. `include_elsewhere=true` keeps jobs outside your location |  |
| POST | `/me/jobs/{match_id}/status` | Save, mark as applied, hide or undo | `status` |
| POST | `/me/jobs/{match_id}/cover-letter` | Write a cover letter | `tone`?, `use_ai`? |
| GET | `/me/jobs/{match_id}/resume-tips` | How well your profile covers the job's keywords |  |
| GET | `/job-categories` | Ready-made search words (*open*) |  |
| GET | `/me/jobs/compare` | Compare 2 to 4 jobs: `?ids=1,2` |  |
| GET | `/me/jobs/{match_id}` | Full description and score breakdown |  |
| GET | `/me/skill-gap` | Skills you have and lack, with a learning plan. Optional `target` role |  |
| GET | `/me/match-weights` | The weight of each part of the score |  |
| PUT | `/me/match-weights` | Change the weights |  |
| GET | `/me/jobs/{match_id}/ready` | The preparation plan for one job |  |
| GET | `/me/employer-jobs` | How many employer openings are stored, and when they were read |  |

## Applying

| Method | Address | What it does | Fields |
|---|---|---|---|
| GET | `/me/platforms` | Which job sites are connected |  |
| DELETE | `/me/platforms/{platform}` | Disconnect a site |  |
| POST | `/me/platforms/{platform}/connect` | Sign in to a site. The password is used once and never stored | `login_url`, `username`, `password`, `store_session`? |
| DELETE | `/me/platforms/{platform}/session` | Delete a saved session |  |
| POST | `/me/input/{key}` | Give the one-time code a sign-in is waiting for | `value` |
| GET | `/me/notifications` | Messages from the form automation |  |
| GET | `/me/answers` | Saved answers |  |
| PUT | `/me/answers/{answer_id}` | Change a saved answer | `answer`, `reuse_permission`? |
| DELETE | `/me/answers/{answer_id}` | Delete a saved answer |  |
| GET | `/me/applications` | Applications handled by the form automation |  |
| POST | `/me/applications` | Start an application | `company`, `title`, `location`?, `url`, `match_score`?, `resume_path`? |
| PATCH | `/me/applications/{app_id}` | Edit an application | `resume_path`?, `cover_letter`?, `values`? |
| POST | `/me/applications/{app_id}/prepare` | Open the form and fill in what is known |  |
| GET | `/me/applications/{app_id}/questions` | Questions that need your answer |  |
| POST | `/me/applications/{app_id}/answers` | Answer them |  |
| GET | `/me/applications/{app_id}/review` | Exactly what would be submitted |  |
| POST | `/me/applications/{app_id}/decision` | Approve or reject that review | `decision`, `snapshot_hash` |
| POST | `/me/applications/{app_id}/submit` | Submit. Works only with an approval of the current review |  |

## Tracker

| Method | Address | What it does | Fields |
|---|---|---|---|
| GET | `/me/tracker` | Tracked applications by stage |  |
| POST | `/me/tracker` | Track a job you found elsewhere | `title`, `company`, `url`?, `location`?, `stage`? |
| GET | `/me/tracker/export.csv` | The tracker as a spreadsheet file |  |
| PATCH | `/me/tracker/{app_id}` | Change stage, notes, recruiter or dates | `stage`?, `notes`?, `recruiter`?, `interview_at`?, `follow_up_at`?, `note`? |
| GET | `/me/tracker/{app_id}/history` | Stage changes |  |

## Documents

| Method | Address | What it does | Fields |
|---|---|---|---|
| GET | `/me/documents` | Your documents |  |
| POST | `/me/documents` | Draft a document, for a job if `match_id` is given | `kind`, `match_id`?, `use_ai`? |
| GET | `/me/documents/styles` | Resume styles |  |
| GET | `/me/documents/{doc_id}/fixes` | Suggested fixes for a resume |  |
| POST | `/me/documents/{doc_id}/fixes` | Apply fixes by `ids`. A new skill needs `confirmed`. This cancels the approval | `ids`, `confirmed`? |
| GET | `/me/documents/{doc_id}/preview` | The document as a web page: `?style=modern` |  |
| GET | `/me/documents/{doc_id}` | One document, with its quality check |  |
| PUT | `/me/documents/{doc_id}` | Edit it. This cancels its approval |  |
| DELETE | `/me/documents/{doc_id}` | Delete it |  |
| POST | `/me/documents/{doc_id}/approve` | Approve it, which allows export |  |
| GET | `/me/documents/{doc_id}/export` | Download: `?format=pdf` or `docx`, and `style` |  |
| POST | `/me/documents/{doc_id}/attach` | Add the approved resume to your resumes, for use in applications |  |

## Assistant, knowledge and AI

| Method | Address | What it does | Fields |
|---|---|---|---|
| POST | `/me/assistant` | Ask a question. Returns the answer and its sources | `question`, `match_ids`? |
| GET | `/me/knowledge` | Your notes and the built-in guides. Filters: `q`, `category` |  |
| POST | `/me/knowledge` | Add a note, or upload a file (multipart) | `title`, `text`, `category`?, `tags`?, `source_url`?, `published_on`? |
| GET | `/me/knowledge/{doc_id}` | One note |  |
| DELETE | `/me/knowledge/{doc_id}` | Delete it |  |
| GET | `/me/ai` | Which AI models are available and which one is used |  |
| PUT | `/me/ai` | Choose the AI | `choice` |
| POST | `/me/ai/test` | Check that the chosen AI answers |  |

## Companies

| Method | Address | What it does | Fields |
|---|---|---|---|
| GET | `/me/companies` | Followed companies, and companies in your matches |  |
| POST | `/me/companies` | Follow a company | `name`, `careers_url`?, `notes`? |
| GET | `/me/companies/compare` | Compare companies: `?ids=1,2` |  |
| PATCH | `/me/companies/{company_id}` | Edit notes or link | `careers_url`?, `notes`? |
| DELETE | `/me/companies/{company_id}` | Stop following |  |
| POST | `/me/companies/{company_id}/check` | Read the careers page now |  |
| GET | `/me/companies/{company_id}/report` | Facts, open roles and trend |  |
| GET | `/companies/directory` | 138 employers with career links (*open*) |  |

## Interviews

| Method | Address | What it does | Fields |
|---|---|---|---|
| GET | `/me/interviews` | Past practice sessions |  |
| POST | `/me/interviews` | Start a practice session | `kind`, `match_id`?, `application_id`?, `count`? |
| GET | `/me/interviews/progress` | Scores over time |  |
| GET | `/me/interviews/prep` | Likely questions for a job: `?match_id=1` |  |
| GET | `/me/interviews/{session_id}` | One session |  |
| DELETE | `/me/interviews/{session_id}` | Delete it |  |
| POST | `/me/interviews/{session_id}/answer` | Answer the current question. Returns score and feedback. 409 if out of order | `index`, `answer` |
| POST | `/me/interviews/{session_id}/follow-up` | Answer the follow-up question for one answer. It can only raise the score | `index`, `answer` |
| POST | `/me/interviews/{session_id}/finish` | End early |  |
| GET | `/me/interviews/{session_id}/report` | The report |  |

## Roadmaps and practice

| Method | Address | What it does | Fields |
|---|---|---|---|
| GET | `/me/roadmaps` | All roadmaps with your progress |  |
| PUT | `/me/roadmaps/topic` | Mark a topic as `learning`, `done` or empty | `topic`, `status` |
| POST | `/me/roadmaps/check/{module}` | Start five questions about one stage |  |
| GET | `/me/roadmaps/{roadmap_id}` | One roadmap with stages and topics |  |
| GET | `/me/practice` | Levels, streak, badges and accuracy |  |
| POST | `/me/practice` | Start an aptitude round or a gym level. Returns the running round if there is one | `kind`, `section`?, `count`?, `difficulty`?, `level`? |
| GET | `/me/practice/{round_id}` | One round. Right answers appear once it is over |  |
| POST | `/me/practice/{round_id}/answer` | Save or change one answer while time is left | `index`, `choice`? |
| POST | `/me/practice/{round_id}/finish` | End the round and get the result |  |

## Automation and inbox

| Method | Address | What it does | Fields |
|---|---|---|---|
| GET | `/me/automation` | Automation settings |  |
| PUT | `/me/automation` | Save them | `enabled`?, `hour`?, `timezone`?, `daily_search`?, `briefing`?, `weekly_report`?, `follow_ups`?, `watch_companies`?, `min_score`?, `email`?, `telegram_chat_id`? |
| POST | `/me/automation/run` | Run one task now. The result goes to the inbox | `task` |
| GET | `/me/briefing` | Today's briefing |  |
| GET | `/me/reports/weekly` | The last 7 days |  |
| GET | `/me/inbox` | Messages |  |
| POST | `/me/inbox/read` | Mark messages as read | `ids`? |
