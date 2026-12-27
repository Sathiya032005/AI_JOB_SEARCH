# Changelog

## 2.0.0 (not released yet)

### Added
- **Match score you can check.** Seven parts (skills, responsibilities, experience, education, meaning, location, salary), the reasons in words, required and optional skills apart, and weights you can change.
- **Job details, comparison and more filters**: work mode, level, visa wording, salary, skill, date, and SmartRecruiters career pages.
- **Application tracker** with stages, notes, recruiter, interview and follow-up dates, history and CSV export.
- **Documents**: tailored resume, cover letter, recruiter email, LinkedIn message, follow-up and statement of purpose. You edit and approve them, then export to PDF, Word or web page.
- **Career assistant** that answers from your own jobs, profile and notes, and shows its sources. **Knowledge base** for your own documents, plus eight built-in guides.
- **Skill gap** with a learning plan.
- **Companies**: follow career pages, see new openings, hiring trends and a report. A directory of 138 employers with checked links.
- **Interview coach**: HR, technical, coding, project and aptitude practice with scores, better answers and a report.
- **Automation** you switch on yourself: daily search, company checks, briefing, weekly report, reminders. Results go to an inbox, and to email or Telegram if the server has them set up.
- **Choice of AI**: off, Ollama on your own computer, Gemini, OpenAI or compatible, Anthropic. Everything works without one.
- **Openings straight from employers.** Public job boards of about 125 employers are read once a day and searched locally, next to the other sources. Switch it off with `JOBAGENT_EMPLOYER_JOBS=0`.
- **Roadmaps** for 43 roles with topics, progress, links and a short check per stage. A finished topic counts in every roadmap that has it.
- **Practice**: timed aptitude rounds, a 40-level interview gym with stars, a daily streak and badges. The server keeps the time and the answers.
- **Get ready**: one page per job with four steps (resume, interview, aptitude, missing skills) and how much of the preparation is done.
- **Spoken interviews**: hear the question, speak the answer, and get one follow-up question when something is missing. Your browser turns speech into text.
- **Quick fixes for resumes** and four resume styles. A skill is added only after you confirm that you have used it.
- **MCP server** with 13 tools, none of which can apply, approve or delete.
- API description at `/openapi.json`, GitHub Actions tests, and documents in `docs/`.

### Changed
- **New look** in light and dark: blue and white by default, with a deep blue dark mode that is used only when someone chooses it, large headings and rounded buttons. The typeface is Inter (SIL Open Font License). Colours are listed at the top of `jobagent/static/css/base.css`.
- **The code is in folders by subject**: `api`, `jobs`, `applications`, `assist`, `career`, `prep` and `background`. Each page of the app has its own file, and the build scripts are in `installers/`.
- **Uses less memory with local AI.** Ollama lets go of the model 2 minutes after the last answer (`OLLAMA_KEEP_ALIVE`).
- **Starting is clearer.** `run.ps1` says what it is waiting for, warns when memory is low, and stops with a message when Docker does not answer.
- **Pages load less data.** Scripts and styles are compressed and sent again only after they change.
- **The match score is a small chart.** Each bar is one part of the score: wider parts count more, taller parts fit better. It replaces the ring.
- **New sign-in page** in blue and white: a short animated example search. It plays once, and not at all when the device asks for less motion.
- **Every page has its own address**, so Back, reload, bookmarks and opening in a new tab work. After a session ends, signing in returns to the same page.
- **Resume text no longer goes to Anthropic just because a key exists.** The server owner must set `AI_PROVIDER`, or the user must choose a cloud model in Settings.
- JobPilot will not submit a job you already marked as applied.
- Resumes, letters and emails no longer present a job title you are searching for as a job you held. The title is used that way only when your work history mentions it.
- Search results are saved in batches, which cuts database calls to about a third.

### Fixed
- A new search no longer removes a job you made a document for or practised for.
- A slow local model can no longer hold up a search. After 20 seconds word matching is used instead.
- Job titles such as Robotics Engineer or Mechanical Design Engineer are read from resumes.
- The dashboard counts applications that already got a reply as sent and finished.
- The desktop window now allows downloads. Not yet tried in the built .exe.

### Database
Migrations `0002_career_platform`, `0003_fill_stages` and `0004_prep_features` run by themselves at the next start. They only add tables and columns and fill in stages for existing applications. Jobs you had marked as applied get a tracker entry. **Make a backup first**, as described in `docs/DEPLOYMENT.md`.

### New dependencies
`python-docx` (Word export) and `tzdata` (time zones).

## 1.0.0
Resume reading, job search with ranking, saved answers, form filling with approval, cover letters, resume tips, dashboard, desktop window and Android app.
