"""Resume reading on messy layouts. Fixtures are built in code; no real files or network."""
from datetime import date

import pytest

from jobagent.career.resume import clean_text, parse_resume, split_sections, years_of_experience
from jobagent.jobs.taxonomy import extract_skills

SPACED = """PRIYA SHARMA
Senior Data Analyst  |  Bengaluru
Mobile: 098765 43210  Email: priya.sharma@gmail.comPhone
https://www.linkedin.com/in/priya-sharma-42/ | github.com/priyas | priyasharma.dev

E D U C A T I O N
B.Sc Mathematics, Fergusson College, 2011-2014
M.Sc Statistics, Pune University, 2014 - 2016
W O R K  E X P E R I E N C E
Senior Data Analyst - Infosys Ltd
Jan'19 \u2013 Present
\u2022 Built Power BI dashboards and SQL pipelines
Data Analyst, TCS
06/2016 \u2013 12/2018
TECHNICAL SKILLS
Python, SQL, Tableau, A/B Testing, Excel
"""


def test_letter_spaced_headings_caps_name_glued_email():
    p = parse_resume(SPACED)
    assert p["full_name"] == "Priya Sharma"
    assert p["email"] == "priya.sharma@gmail.com"
    assert p["phone"] == "098765 43210"
    assert p["location"] == "Bengaluru"
    assert p["linkedin_url"] == "https://www.linkedin.com/in/priya-sharma-42"
    assert p["github_url"] == "https://github.com/priyas"
    assert p["portfolio_url"] == "https://priyasharma.dev"
    assert p["education_summary"].startswith("M.Sc")  # highest qualification wins
    assert {"Senior Data Analyst", "Data Analyst"} <= set(p["job_titles"])
    assert {"Power BI", "SQL", "Tableau", "A/B Testing", "Python"} <= set(p["skills"])
    assert p["years_experience"] > 9  # two separate jobs, summed


def test_labelled_name_and_international_phone_fresher():
    p = parse_resume("Name: Mr. Arun Patel Phone +1 (415) 555-0199\narun@startup.io\nObjective: fresher\n"
                     "Education\nBachelor of Engineering in Computer Science 2020-2024\nSkills: Java; Spring Boot; MySQL")
    assert p["full_name"] == "Arun Patel"
    assert p["phone"] == "+1 (415) 555-0199"
    assert p["years_experience"] == 0
    assert {"Java", "Spring Boot", "MySQL"} <= set(p["skills"])


def test_nothing_is_invented():
    p = parse_resume("Some random text about gardening and cooking that has no contact details at all in it.")
    assert set(p) <= {"skills"} and "full_name" not in p and "email" not in p and "phone" not in p


def test_explicit_years_and_apostrophe_dates():
    sec = split_sections("Summary\nBackend engineer with 6+ years of professional experience\n")
    assert years_of_experience(sec) == 6
    sec = split_sections("Experience\nDev, Acme\nMar'20 - Mar'22\n")
    assert years_of_experience(sec, date(2026, 1, 1)) == 2.0


def test_education_dates_not_counted_as_experience():
    sec = split_sections("Education\nB.Tech 2012 - 2016\nExperience\nEngineer, X\n2016 - 2018")
    assert years_of_experience(sec, date(2026, 1, 1)) < 3  # not 2012-2016 as well
    sec = split_sections("Education\nB.Tech 2012 - 2016\nExperience\nEngineer, X\nMay 2016 - May 2018")
    assert years_of_experience(sec, date(2026, 1, 1)) == 2.0


def test_clean_text_fixes_pdf_artifacts():
    out = clean_text("Dev\u00a0Ops \ufb01nal\u200b\nline  one\nline  one\n\x00x")
    assert "DevOps" not in out and "Dev Ops final" in out and "\x00" not in out


def test_github_not_taken_from_repo_path_and_phone_ignores_dates():
    p = parse_resume("Jo Smith\njo@x.io\nworked 2019-2022 at Acme\ngithub.com/josmith/some-repo\nExperience\nDev\n2019 - 2022")
    assert p["github_url"] == "https://github.com/josmith"
    assert "phone" not in p


@pytest.mark.parametrize("text,expected", [
    ("Terraform, Ansible, Kubernetes and GraphQL", {"Terraform", "Ansible", "Kubernetes", "GraphQL"}),
    ("Experience with MLflow, Hugging Face and dbt", {"MLflow", "Hugging Face", "dbt"}),
    ("Zendesk and Freshdesk support, GAAP and IFRS", {"Zendesk", "Freshdesk", "GAAP", "IFRS"}),
])
def test_expanded_taxonomy(text, expected):
    assert expected <= set(extract_skills(text))


def test_taxonomy_ignores_plain_english():
    assert extract_skills("Good word processing and lean thinking, shell company audit") == []


@pytest.mark.parametrize("line,want", [
    ("Robotics Engineer, Acme", "Robotics Engineer"), ("Senior Embedded Software Engineer | Bosch", "Senior Embedded Software Engineer"),
    ("Mechanical Design Engineer", "Mechanical Design Engineer"), ("Python Developer - Globex", "Python Developer")])
def test_titles_outside_software_are_read(line, want):
    text = f"Asha Rao\nasha@x.io\nSkills\nPython\nExperience\n{line}\nJan 2023 - Present\nBuilt things\nEducation\nB.Tech\n"
    assert parse_resume(text)["job_titles"] == [want]
