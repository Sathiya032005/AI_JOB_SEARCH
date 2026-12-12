import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from jobagent.db import Base, User
from jobagent.memory import ApplicationMemory, classify_question


@pytest.fixture
def db():
    eng = create_engine("sqlite://")
    Base.metadata.create_all(eng)
    s = sessionmaker(eng)()
    s.add_all([User(id=1, email="a@x.io"), User(id=2, email="b@x.io")])
    s.commit()
    return s


def test_related_salary_questions_share_answer(db):
    m = ApplicationMemory(db, 1)
    m.save("What is your expected annual salary?", "₹4,00,000 per annum")
    s = m.lookup("What is your expected CTC?")
    assert s and s.answer == "₹4,00,000 per annum" and s.auto_fill


def test_current_vs_expected_salary_not_confused(db):
    m = ApplicationMemory(db, 1)
    m.save("Expected salary", "₹4,00,000")
    assert m.lookup("What is your current CTC?") is None
    assert classify_question("Salary?").category is None  # ambiguous -> ask


def test_sensitive_never_auto(db):
    m = ApplicationMemory(db, 1)
    m.save("Are you legally authorized to work in India?", "Yes")
    assert classify_question("Do you have a disability?").sensitive
    assert m.lookup("Are you authorised to work in India?") is None  # reuse_permission=ask


def test_memory_is_private_per_user(db):
    ApplicationMemory(db, 1).save("Notice period", "30 days")
    assert ApplicationMemory(db, 2).lookup("What is your notice period?") is None


def test_validation(db):
    m = ApplicationMemory(db, 1)
    with pytest.raises(ValueError):
        m.save("LinkedIn profile URL", "not a url")
    with pytest.raises(ValueError):
        m.save("Years of experience", "lots")
