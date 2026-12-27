"""The scoring engine: what must rank high, low, and why."""
import pytest

from jobagent.jobs import jobsearch
from jobagent.jobs.matching import WEIGHTS, Candidate, apply_semantic, clean_weights, combine, degree_level, score_job, split_requirements

ME = Candidate(titles=["Robotics Engineer"], skills=["Python", "ROS", "C++", "Linux"], years=2, location="Bengaluru",
               education="B.Tech in Mechatronics", background="Built a ROS navigation stack in Python and C++ for a warehouse robot")
JD = ("We build warehouse robots. Requirements:\nROS and C++ in production\nPython on Linux\n2+ years of experience\n"
      "Bachelor's degree in engineering\nNice to have:\nGazebo\nDocker\n" + "You will design navigation and control for robots. " * 5)


def score(c=ME, **kw):
    base = {"title": "Robotics Engineer", "description": JD, "location": "Bengaluru, India", "remote": False}
    return score_job(c, **(base | kw))


def test_good_match_explains_itself():
    m = score()
    d = m.details
    assert m.score >= 80 and d["category"] == "Excellent match"
    assert d["missing_required"] == [] and set(d["missing_optional"]) == {"Gazebo", "Docker"}
    assert d["parts"]["salary"] is None  # not stated, so not scored
    assert d["parts"]["education"] == 1.0 and d["experience"] == {"required": 2, "yours": 2}
    assert any("title" in r for r in d["reasons"])


def test_optional_skills_cost_little_and_required_ones_more():
    base = score().score
    optional = score(description=JD + "\nTerraform").score        # still under 'Nice to have'
    required = score(description=JD.replace("ROS and C++", "ROS, C++, Kubernetes, Terraform, FPGA")).score
    assert base - optional <= 3 and required < optional


def test_generic_words_do_not_make_a_match():
    m = score(title="Sales Manager", description="Fast paced team. Communication and Excel. You will manage client work. " * 6)
    assert m.score < 30 and m.details["category"] == "Low match"
    assert score_job(Candidate(), title="Anything", description="", location="", remote=False).score < 35


def test_experience_education_salary_location():
    assert score(description=JD.replace("2+ years", "9+ years")).note.startswith("Asks for 9+ years")
    phd = score(description=JD.replace("Bachelor's degree", "PhD"))
    assert phd.details["education"] == {"required": "PhD", "ok": False} and phd.score < score().score
    assert degree_level("BE a leader, be bold") is None  # ordinary words aren't degrees
    paid = Candidate(**{**ME.__dict__, "min_salary": 1_000_000})
    ok = score(paid, salary={"max": 1_200_000, "currency": "INR"})
    low = score(paid, salary={"max": 500_000, "currency": "INR"})
    other = score(paid, salary={"max": 50_000, "currency": "USD"})
    assert ok.details["salary_ok"] and low.details["salary_ok"] is False and low.score < ok.score
    assert other.details["salary_ok"] is None  # no guessing at exchange rates
    assert score(location="Berlin, Germany").score < score().score


def test_weights_and_semantic():
    assert sum(WEIGHTS.values()) == 100
    only_location = Candidate(**{**ME.__dict__, "weights": {k: 0 for k in WEIGHTS} | {"location": 10}})
    assert score(only_location).score == 100
    for bad in ({"x": 1}, {"skills": -1}, {"skills": "5"}, {"skills": True}, {k: 0 for k in WEIGHTS}):
        with pytest.raises(ValueError):
            clean_weights(bad)
    assert combine({"skills": None}, WEIGHTS, 1) == 0
    m = score()
    before = m.score
    apply_semantic(m, -3)
    assert m.details["parts"]["semantic"] == 0 and m.score < before


def test_split_requirements_inline_and_heading():
    req, opt = split_requirements("Must have Python and SQL. Docker is a plus. AWS preferred")
    assert req == ["Python", "SQL"] and set(opt) == {"Docker", "AWS"}
    assert split_requirements("Python is a plus\nRequirements\nPython")[1] == []


def test_level_mode_visa_and_smartrecruiters():
    f = jobsearch
    assert f.detect_level("Software Engineer Intern") == "internship"
    assert f.detect_level("Engineer", "Freshers can apply") == "fresher"
    assert f.detect_level("Engineer", "3 years of experience") == "mid" and f.detect_level("Senior Engineer") == "senior"
    assert f.detect_level("Engineer") == ""
    assert f.detect_work_mode(True, "Remote", "hybrid schedule") == "hybrid" and f.detect_work_mode(False, "") == ""
    assert f.detect_visa("We offer visa sponsorship") == "yes" and f.detect_visa("We cannot provide visa sponsorship") == "no"
    assert f.detect_visa("Use your Visa card") == ""
    assert f.parse_board("https://jobs.smartrecruiters.com/Bosch/123") == ("smartrecruiters", "Bosch")


def test_slow_embedding_model_does_not_hold_up_a_search(monkeypatch):
    import httpx

    from jobagent.assist import ai
    waits = []

    def slow(url, timeout, json):
        waits.append((timeout, len(json["input"])))
        raise httpx.ReadTimeout("loading the model")
    monkeypatch.setattr(ai, "embed_model", lambda: "nomic-embed-text")
    monkeypatch.setattr(ai.httpx, "post", slow)
    assert ai.embed(["text"] * 200, budget=20) is None  # word overlap is used instead
    assert len(waits) == 1 and waits[0][0] <= 20 and waits[0][1] == 32


def test_embeddings_are_joined_across_batches(monkeypatch):
    import httpx

    from jobagent.assist import ai

    def post(url, timeout, json):
        return httpx.Response(200, json={"embeddings": [[float(t.split()[-1])] for t in json["input"]]},
                              request=httpx.Request("POST", url))
    monkeypatch.setattr(ai, "embed_model", lambda: "nomic-embed-text")
    monkeypatch.setattr(ai.httpx, "post", post)
    assert ai.embed([str(i) for i in range(70)]) == [[float(i)] for i in range(70)]
