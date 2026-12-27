"""Compare the user's skills with what their target jobs ask for, and suggest what to learn next."""
from __future__ import annotations

from collections import Counter

from ..jobs.matching import title_similarity
from ..models import JobMatch, User
from .coach import _has

# Typical requirements, used when there are too few matching postings to count.
ROLES = {
    "AI Engineer": (["Python", "Machine Learning", "PyTorch", "LLM", "SQL", "Git"], ["Docker", "AWS", "LangChain", "FastAPI"]),
    "Machine Learning Engineer": (["Python", "Machine Learning", "PyTorch", "TensorFlow", "SQL", "Git"], ["Docker", "Kubernetes", "AWS", "MLflow"]),
    "Data Scientist": (["Python", "SQL", "Machine Learning", "Pandas", "Statistics"], ["TensorFlow", "Tableau", "Spark", "AWS"]),
    "Data Analyst": (["SQL", "Excel", "Power BI", "Python"], ["Tableau", "Statistics", "Pandas"]),
    "Software Engineer": (["Git", "SQL", "Python", "Java"], ["Docker", "AWS", "CI/CD", "Linux"]),
    "Python Developer": (["Python", "Django", "SQL", "Git"], ["Docker", "AWS", "FastAPI", "PostgreSQL"]),
    "Frontend Developer": (["JavaScript", "HTML", "CSS", "React", "Git"], ["TypeScript", "Next.js", "Figma"]),
    "Full Stack Developer": (["JavaScript", "React", "Node.js", "SQL", "Git"], ["TypeScript", "Docker", "AWS", "MongoDB"]),
    "DevOps Engineer": (["Linux", "Docker", "Kubernetes", "AWS", "CI/CD", "Git"], ["Terraform", "Ansible", "Python"]),
    "Robotics Engineer": (["ROS", "C++", "Python", "Linux"], ["Computer Vision", "MATLAB", "SolidWorks", "Embedded Systems"]),
    "Embedded Systems Engineer": (["C++", "Embedded Systems", "RTOS", "Firmware"], ["STM32", "MQTT", "Python", "PCB Design"]),
    "IoT Engineer": (["Python", "C++", "MQTT", "Embedded Systems"], ["AWS", "Raspberry Pi", "Arduino", "Linux"]),
    "Cybersecurity Analyst": (["Network Security", "Linux", "SIEM"], ["Python", "Wireshark", "Penetration Testing"]),
}
# Skills in one family carry over to each other.
FAMILIES = [
    ("React", "Angular", "Vue.js", "Next.js", "Svelte"), ("Django", "Flask", "FastAPI", "Spring Boot", "Express.js", "Rails"),
    ("AWS", "Azure", "GCP"), ("PostgreSQL", "MySQL", "SQL Server", "Oracle", "SQL"), ("MongoDB", "DynamoDB", "Cassandra", "Redis"),
    ("PyTorch", "TensorFlow", "Keras", "scikit-learn"), ("Power BI", "Tableau", "Looker", "Excel"), ("Java", "C#", "Kotlin", "Scala"),
    ("C++", "Embedded Systems", "Firmware", "Rust"), ("JavaScript", "TypeScript"), ("Docker", "Kubernetes", "Podman"), ("Terraform", "Ansible", "CloudFormation"),
    ("Jenkins", "GitHub Actions", "GitLab CI", "CI/CD"), ("Selenium", "Playwright", "Cypress"), ("ROS", "Gazebo", "MATLAB", "Simulink"),
    ("Arduino", "Raspberry Pi", "ESP32"), ("Figma", "Adobe XD"),
]
# (what to learn first, a project that proves it)
LEARN = {
    "python": ("Functions, data structures, files, virtual environments and testing", "A command-line tool that cleans a messy CSV file, with tests"),
    "sql": ("Joins, grouping, window functions and indexes", "Answer ten business questions from a public dataset, with the queries in a repository"),
    "docker": ("Images, layers, volumes, networks and Compose", "Package one of your existing projects so it starts with a single command"),
    "kubernetes": ("Pods, deployments, services and config, on a local cluster", "Run your Docker project on kind or minikube with a rolling update"),
    "aws": ("IAM, S3, EC2, Lambda and billing alerts", "Host a small API on the free tier, with a budget alarm"),
    "machine learning": ("Train and test splits, common models, metrics and overfitting", "Predict one outcome from a public dataset and explain the errors"),
    "pytorch": ("Tensors, autograd, data loaders and the training loop", "Fine-tune a small image or text classifier and report its test accuracy"),
    "tensorflow": ("Keras layers, callbacks and saving models", "Train an image classifier and serve it behind an API"),
    "llm": ("Prompts, embeddings, retrieval and evaluation", "A question-answering tool over your own notes, running a local model"),
    "langchain": ("Chains, retrievers and tool calls", "A document assistant that cites its sources"),
    "react": ("Components, state, effects and routing", "A dashboard that reads a public API, with loading and error states"),
    "git": ("Branches, pull requests, rebasing and resolving conflicts", "Contribute a small fix to an open source project"),
    "ros": ("Nodes, topics, services and launch files in ROS 2", "Drive a simulated robot in Gazebo that avoids obstacles"),
    "power bi": ("Data modelling, DAX measures and refresh", "A sales dashboard on public data with three clear findings"),
    "linux": ("Shell, permissions, processes, services and logs", "Set up a server that restarts your app by itself"),
    "ci/cd": ("Pipelines, tests on every push and safe deploys", "Add an automatic test and deploy pipeline to one project"),
    "terraform": ("State, modules and plans", "Describe your cloud project as code and rebuild it from nothing"),
    "embedded systems": ("Registers, interrupts, timers and memory limits", "A sensor logger on a low-cost board"),
}


# Words shared by unrelated jobs: "Data Engineer" is not close to "Robotics Engineer".
_GENERIC = set("engineer developer analyst manager specialist consultant associate senior junior lead intern trainee executive officer".split())


def _same_field(target: str, title: str) -> bool:
    field = " ".join(w for w in target.split() if w.lower().strip(",.") not in _GENERIC)
    return title_similarity([field or target], title) >= 0.5


def _demand(uid: int, target: str) -> tuple[Counter, Counter, int]:
    required, optional, n = Counter(), Counter(), 0
    for m in JobMatch.objects.filter(user_id=uid).exclude(status="hidden").select_related("job").defer("job__raw"):
        if target and not _same_field(target, m.job.title):
            continue
        n += 1
        d = m.details or {}
        if "missing_required" in d:
            optional.update(d.get("missing_optional") or [])
            required.update([*m.matched, *(d.get("missing_required") or [])])
        else:  # found before the score breakdown existed
            required.update([*m.matched, *(m.missing or [])])
    return required, optional, n


def analyze(uid: int, target: str = "") -> dict:
    profile = User.objects.get(pk=uid).profile or {}
    titles = profile.get("job_titles") or []
    if isinstance(titles, str):
        titles = titles.split(",")
    target = target.strip()[:100] or (titles[0].strip() if titles else "")
    required, optional, n = _demand(uid, target)
    based_on = f"{n} of your matched jobs"
    if n < 3:
        role = max(ROLES, key=lambda r: title_similarity([target], r)) if target else None
        if role and _same_field(target, role):  # typical skills go first, so one unusual advert can't lead the list
            required = Counter(dict.fromkeys(ROLES[role][0], 1)) + required
            optional = Counter(dict.fromkeys(ROLES[role][1], 1)) + optional
            based_on = f"typical requirements for {role}" + (f" and {n} matched job{'s' if n > 1 else ''}" if n else "")
        elif not n:
            based_on = "nothing yet"
    rows = lambda c: [{"skill": s, "demand": k} for s, k in c.most_common(15)]
    have = Counter({s: k for s, k in (required + optional).items() if _has(profile, s)})
    miss_req = Counter({s: k for s, k in required.items() if s not in have})
    miss_opt = Counter({s: k for s, k in optional.items() if s not in have and s not in miss_req})
    transferable = []
    for s in [*miss_req, *miss_opt]:
        for family in FAMILIES:
            if s in family and (own := [x for x in family if x != s and _has(profile, x)]):
                transferable.append({"have": own[0], "helps_with": s})
                break
    roadmap = []
    for s, k in (miss_req.most_common(4) + miss_opt.most_common(2)):
        learn, project = LEARN.get(s.lower(), (f"A beginner course or book on {s}, then one worked example you repeat yourself", f"Something small and finished that shows {s}, with a short write-up"))
        roadmap.append({"skill": s, "learn": learn, "project": project,
                        "why": f"Asked for in {k} matched job{'s' if k > 1 else ''}" if n else "Usually asked for in this role"})
    return {"target": target, "based_on": based_on, "have": rows(have), "missing_required": rows(miss_req), "missing_optional": rows(miss_opt),
            "transferable": transferable[:8], "roadmap": roadmap,
            "note": "These are learning ideas. Add a skill to your profile only once you can really use it."}
