import pytest

from jobagent.applications.memory import ApplicationMemory, classify_question
from jobagent.models import User

pytestmark = pytest.mark.django_db


@pytest.fixture
def users():
    return [User.objects.create(email=e).id for e in ("a@x.io", "b@x.io")]


def test_related_salary_questions_share_answer(users):
    m = ApplicationMemory(users[0])
    m.save("What is your expected annual salary?", "₹4,00,000 per annum")
    s = m.lookup("What is your expected CTC?")
    assert s and s.answer == "₹4,00,000 per annum" and s.auto_fill


def test_current_vs_expected_salary_not_confused(users):
    m = ApplicationMemory(users[0])
    m.save("Expected salary", "₹4,00,000")
    assert m.lookup("What is your current CTC?") is None
    assert classify_question("Salary?").category is None  # ambiguous -> ask


def test_sensitive_never_auto(users):
    m = ApplicationMemory(users[0])
    m.save("Are you legally authorized to work in India?", "Yes")
    assert classify_question("Do you have a disability?").sensitive
    assert m.lookup("Are you authorised to work in India?") is None  # reuse_permission=ask


def test_memory_is_private_per_user(users):
    ApplicationMemory(users[0]).save("Notice period", "30 days")
    assert ApplicationMemory(users[1]).lookup("What is your notice period?") is None


def test_validation(users):
    m = ApplicationMemory(users[0])
    with pytest.raises(ValueError):
        m.save("LinkedIn profile URL", "not a url")
    with pytest.raises(ValueError):
        m.save("Years of experience", "lots")
