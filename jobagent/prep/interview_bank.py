"""Interview questions with the points a good answer covers. Data only; interview.py picks and scores.

Points are written "label: accepted wording|other wording; next label: ...". A wording matches from the
start of a word, so "index" also finds "indexes". The first wording needs no special form."""
from __future__ import annotations

import hashlib


def _id(prefix: str, text: str) -> str:
    return f"{prefix}:{hashlib.sha1(text.encode()).hexdigest()[:10]}"


def points(spec: str) -> list[dict]:
    out = []
    for part in spec.split(";"):
        label, _, words = part.partition(":")
        out.append({"label": label.strip(), "any": [w.strip() for w in words.split("|") if w.strip()]})
    return out


# Skill -> area. Areas decide what to fall back on when a user's own skills run out of questions.
AREAS = {
    "software": ("Python", "Django", "FastAPI", "JavaScript", "TypeScript", "React", "Node.js", "Java", "Spring Boot", "C++", "REST APIs",
                 "Git", "HTML", "CSS", "Unit Testing", "Test Automation", "Microservices"),
    "data": ("SQL", "MongoDB", "Redis", "Machine Learning", "Deep Learning", "LLM", "Pandas", "Data Analysis", "Excel", "Power BI",
             "Statistics", "ETL"),
    "infrastructure": ("Docker", "Kubernetes", "AWS", "Linux", "CI/CD", "Networking", "Cybersecurity"),
    "hardware": ("Embedded Systems", "IoT", "Robotics"),
    "business": ("Agile", "Project Management", "SEO", "PPC", "Customer Support", "Sales", "Accounting"),
}
AREA_OF = {s: a for a, skills in AREAS.items() for s in skills}

# Skills that are tested by another skill's questions.
COVERED_BY = {
    "PostgreSQL": "SQL", "MySQL": "SQL", "SQL Server": "SQL", "SQLite": "SQL", "Oracle": "SQL", "MariaDB": "SQL",
    "EC2": "AWS", "S3": "AWS", "Cloud Computing": "AWS", "Serverless": "AWS", "Next.js": "React", "Redux": "React",
    "Express.js": "Node.js", "Spring MVC": "Spring Boot", "Hibernate": "Spring Boot", "GitHub Actions": "CI/CD", "Jenkins": "CI/CD",
    "GitLab CI": "CI/CD", "DevOps": "CI/CD", "Bitbucket": "Git", "Unix": "Linux", "Bash": "Linux", "TCP/IP": "Networking",
    "DNS": "Networking", "Load Balancing": "Networking", "Network Security": "Cybersecurity", "Penetration Testing": "Cybersecurity",
    "Vulnerability Assessment": "Cybersecurity", "Data Science": "Machine Learning", "scikit-learn": "Machine Learning",
    "Predictive Modeling": "Machine Learning", "TensorFlow": "Deep Learning", "PyTorch": "Deep Learning", "Keras": "Deep Learning",
    "RAG": "LLM", "LangChain": "LLM", "Prompt Engineering": "LLM", "Data Visualization": "Data Analysis", "DAX": "Power BI",
    "Data Engineering": "ETL", "Data Pipelines": "ETL", "Data Warehousing": "ETL", "Airflow": "ETL", "A/B Testing": "Statistics",
    "Pytest": "Unit Testing", "JUnit": "Unit Testing", "Jest": "Unit Testing", "TDD": "Unit Testing", "Selenium": "Test Automation",
    "Playwright": "Test Automation", "Cypress": "Test Automation", "Quality Assurance": "Test Automation",
    "Manual Testing": "Test Automation", "Regression Testing": "Test Automation", "Arduino": "Embedded Systems",
    "Raspberry Pi": "IoT", "Scrum": "Agile", "Kanban": "Agile", "Google Ads": "PPC", "Amazon PPC": "PPC", "SEM": "PPC",
    "Meta Ads": "PPC", "Customer Success": "Customer Support", "Technical Support": "Customer Support",
    "Business Development": "Sales", "Lead Generation": "Sales", "Inside Sales": "Sales", "B2B Sales": "Sales",
    "Bookkeeping": "Accounting", "General Ledger": "Accounting", "Accounts Payable": "Accounting", "Flask": "REST APIs",
    "Google Sheets": "Excel", "Microsoft Office": "Excel", "ROS": "Robotics", "Gazebo": "Robotics", "MoveIt": "Robotics",
    "SLAM": "Robotics", "Motion Planning": "Robotics", "Path Planning": "Robotics", "Sensor Fusion": "Robotics", "LiDAR": "Robotics",
    "Kinematics": "Robotics", "Control Systems": "Robotics", "RTOS": "Embedded Systems", "Firmware": "Embedded Systems",
    "ESP32": "Embedded Systems", "STM32": "Embedded Systems", "CAN Bus": "Embedded Systems", "MQTT": "IoT", "Wireshark": "Networking",
}

# Wanted by employers but not in the shared skill list.
EXTRA_SKILLS = {"Robotics": r"\b[Rr]obot(?:ics?|s)?\b|\bROBOTICS\b"}

# (skill, question, hint, points, model answer)
_TECHNICAL = [
    ("Python", "What is the difference between a list and a tuple in Python, and when would you pick each one?",
     "Think about what you can do to each after creating it.",
     "a list can be changed: mutable|can change|can be changed|modif|append; a tuple cannot be changed: immutable|cannot change|can't change|cannot be changed|can't be changed|fixed;"
     "a tuple can be a dictionary key: hashable|dictionary key|dict key|key in a dict|as a key|as keys; when to use which: use a list|use a tuple|use tuple|use list|constants|records|coordinates|collection that",
     "A list is mutable, so you can append, remove or replace items. A tuple is immutable, so it is fixed once created. Because of that a tuple of "
     "hashable values can be a dictionary key. I use a list for a collection that grows or changes, and a tuple for a small fixed record such as coordinates."),
    ("Python", "What is a decorator in Python and what would you use one for?", "Describe what goes in and what comes out.",
     "takes a function: takes a function|accepts a function|receives a function|function as an argument|function as argument; returns a wrapped function: wrap|returns a new function|returns another function|returns a function;"
     "leaves the original code alone: without changing|without modifying|without editing|extra behaviour|extra behavior|adds behaviour|adds behavior; a real use: logging|timing|cache|caching|login|authenticat|permission|retry|route",
     "A decorator takes a function and returns a new function that wraps it, so you add behaviour before or after the call without changing the original code. "
     "The @name syntax applies it. Common uses are logging, timing, caching and checking permissions. functools.wraps keeps the original name and docstring."),
    ("Python", "What is a generator in Python, and why might you prefer one over building a full list?", "Think about a very large file.",
     "uses yield: yield; produces values one at a time: one at a time|lazy|lazily|on demand|one by one; saves memory: memory; can be used up only once: once|exhaust|used up|single pass",
     "A generator is a function that uses yield to hand back values one at a time, on demand. It keeps only its current state, so it needs very little memory "
     "even for a huge file or an endless stream. The trade-off is that you can loop over it only once and you can't index into it."),
    ("Python", "What does the GIL mean for a Python program, and how do you work around it?", "Compare two programs: one that waits a lot and one that calculates a lot.",
     "one thread runs Python code at a time: one thread|single thread|only one|global interpreter lock; processor-heavy work does not speed up with threads: cpu|computation|number crunching;"
     "threads still help with waiting: i/o|io bound|io-bound|network calls|waiting on|disk; use processes or native code: multiprocess|processes|numpy|c extension|async",
     "In standard CPython the global interpreter lock lets only one thread run Python bytecode at a time. Threads therefore don't speed up CPU-bound work, but they "
     "still help with I/O, because the lock is released while waiting. For CPU-heavy work I would use multiprocessing or libraries such as NumPy that release the lock."),
    ("Python", "How does exception handling work in Python, and what makes it good or bad?", "Describe the blocks, then one bad habit.",
     "try and except: except block|and except|except clause|try block|except:|except valueerror; finally for cleanup: finally|clean up|cleanup|context manager; catch specific errors: specific|valueerror|keyerror|bare except|narrow; log or re-raise: log|re-raise|reraise|raise again|raise it",
     "Code that may fail goes in a try block, and except handles the errors you expect. else runs if nothing failed, and finally always runs, so it is for cleanup. "
     "Good handling catches specific exceptions such as ValueError, and logs or re-raises anything it can't fix. A bare except hides real bugs."),
    ("Django", "What is the N+1 query problem in Django and how do you fix it?", "Picture a page that lists 100 books with their authors.",
     "one extra query for each row: each row|per row|for each|every row|every object|in a loop|per object; select_related for foreign keys: select related; prefetch_related for many relations: prefetch related;"
     "how you find it: debug toolbar|assertnumqueries|query count|count queries|counting queries|query log|django silk",
     "It happens when you load a list with one query and then touch a relation in a loop, so Django runs one more query for each row. select_related fixes foreign keys "
     "with a join, and prefetch_related fetches many-to-many or reverse relations in one extra query. I find it with the debug toolbar or a test using assertNumQueries."),
    ("Django", "What happens between a browser request and the response in a Django application?", "Follow it through the layers.",
     "middleware runs: middleware; the URL is matched to a view: urlconf|url pattern|urls.py|url resolver|routes the url|url is matched|matches the url; the view does the work: view; the model layer reads the database: model|orm|database; a template or JSON is returned: template|json|render",
     "The server passes the request through middleware, then Django matches the URL against the patterns in urls.py and calls the view. The view checks input, uses models "
     "to read or write the database through the ORM, and renders a template or returns JSON. The response goes back through the middleware to the browser."),
    ("Django", "What are Django migrations and how would you handle one safely on a live database?", "Think about tables that already hold a lot of data.",
     "they record schema changes: schema|model changes|changes to models|table structure; makemigrations and migrate: makemigrations|manage.py migrate|migrate command; kept in version control: version control|git|commit;"
     "avoid breaking running code: backward compatible|nullable|null first|two steps|in steps|backfill|lock|backup|staging",
     "Migrations are files that record schema changes. makemigrations creates them from the models and migrate applies them, and they are committed to Git so every "
     "environment matches. On a live system I add a column as nullable first, backfill the data, then add the constraint, because long locks and old running code can break. I test it on a copy first."),
    ("FastAPI", "Why might a team choose FastAPI for a new service, and what does it do with type hints?", "Consider input checking and documentation.",
     "validates input from types: validat|pydantic; generates documentation: openapi|swagger|automatic docs|generates doc|interactive doc; supports async: async|asynchronous|concurren; dependency injection: depends|dependency|dependencies",
     "FastAPI reads type hints and Pydantic models to validate and convert request data, and it returns a clear error when input is wrong. From the same types it generates "
     "OpenAPI documentation. It supports async handlers, which suits work that waits on the network, and its dependency system makes things like a database session or the current user easy to reuse."),
    ("SQL", "Explain the difference between INNER JOIN and LEFT JOIN.", "Picture two tables where some rows have no partner.",
     "INNER JOIN keeps only matching rows: matching rows|matching records|only matching|only the matching|match in both|matches in both|exist in both|only rows that|both tables; LEFT JOIN keeps every row from the left table: all rows from the left|all rows from left|all records from left|all records from the left|every record from the left|all rows of the left|every row from the left|all the rows from the left|all customers|every customer|all left;"
     "missing values become NULL: null; a practical example: for example|orders|without orders|no orders",
     "An inner join returns only the rows that match in both tables. A left join returns every row from the left table, and fills the right side with NULL when there is no match. "
     "For example, customers left join orders shows all customers, including the ones with no orders."),
    ("SQL", "What does a database index do, and why not put one on every column?", "Think about both SELECT and INSERT.",
     "faster lookups: faster|speed|quick; avoids reading the whole table: full table scan|full scan|whole table|every row|b-tree|b tree|sorted structure; slower writes: slow down write|slows write|slower write|slows insert|slows down insert|insert, update|inserts and updates|every write|each write|write cost; uses storage: storage|disk|space",
     "An index is a sorted structure, usually a B-tree, that lets the database find rows faster instead of scanning the whole table. It costs disk space, and every insert, update or delete "
     "has to update it too, so each index makes writes slower. I index columns used in filters, joins and sorting, and check the query plan."),
    ("SQL", "What is the difference between WHERE and HAVING?", "One of them can use COUNT.",
     "WHERE filters rows: filters rows|filter rows|individual rows|each row|row level; WHERE runs before grouping: before group|before the group|before aggregat|before rows are grouped; HAVING filters groups: filters groups|filter groups|groups; HAVING works with totals: aggregate|sum|average|total",
     "WHERE filters individual rows before grouping. HAVING filters groups after GROUP BY, so it can use aggregate functions such as SUM. For example, HAVING SUM(amount) > 1000 keeps customers whose total "
     "is over 1000. Filtering early with WHERE is usually faster because fewer rows get grouped."),
    ("SQL", "What are the ACID properties of a transaction?", "Use a bank transfer to explain them.",
     "atomicity, all or nothing: atomic|all or nothing; consistency, rules stay true: consisten; isolation from other transactions: isolat; durability after commit: durab|survive",
     "Atomicity means all steps succeed or none do, so money never leaves one account without reaching the other. Consistency means constraints still hold afterwards. "
     "Isolation means concurrent transactions don't see each other's half-finished work. Durability means a committed change survives a crash."),
    ("SQL", "What is normalisation, and when would you go against it on purpose?", "Think about where the same fact is stored.",
     "less repeated data: duplicat|redundan|repeated data|stored once|same data; avoids update errors: anomal|inconsisten|update in one place|one place; splits data into related tables: separate tables|related tables|split|foreign key;"
     "denormalise for faster reads: read performance|faster read|reporting|fewer joins|denormali",
     "Normalisation splits data into related tables so each fact is stored once. That removes duplicate data and avoids update anomalies where two copies disagree. "
     "I might denormalise for reporting or a very busy read path, because fewer joins make reads faster, and accept the extra work of keeping copies in sync."),
    ("MongoDB", "When would you choose a document database such as MongoDB over a relational one?", "Consider the shape of the data and how it is read.",
     "flexible structure: flexible|schemaless|schema-less|no fixed schema|varying|different fields; related data kept together: embed|nested|single document|one document|together; scales across servers: shard|horizontal|scale out; relational is better for joins and strict rules: join|transaction|constraints",
     "I would choose it when records have a flexible structure and are read as a whole, because nested data can be embedded in one document. It also shards across servers for large volumes. "
     "If the data has many relationships, needs joins or strict constraints, a relational database is usually the better choice."),
    ("Redis", "How would you use Redis as a cache, and what can go wrong?", "Think about what happens after the original data is edited.",
     "check the cache first, then the database: cache aside|cache-aside|check the cache|looks in the cache|look in the cache|cache miss|on a miss; expiry time: ttl|expir|time to live; stale data: stale|out of date|outdated|invalidat; memory is limited: evict|memory|lru",
     "With cache-aside, the app checks the cache first, and on a miss reads the database and stores the result with a TTL. The main risk is stale data, so I invalidate the key when the "
     "record changes. Memory is limited, so I set an eviction policy such as LRU. I also plan for many requests missing at once and for Redis being down."),
    ("JavaScript", "What is a closure in JavaScript? Give a use for it.", "Think about a function created inside another function.",
     "remembers outer variables: remember|outer variable|outer scope|enclosing|lexical|surrounding; works after the outer function has finished: after the outer|has returned|has finished|even after; a practical use: private|counter|callback|event handler|factory|debounce",
     "A closure is a function that remembers variables from the scope where it was created, even after the outer function has returned. For example, a makeCounter function can return an "
     "inner function that increases a private count nobody else can touch. Closures are also behind callbacks and debounce helpers."),
    ("JavaScript", "How does the event loop let JavaScript handle many tasks on one thread?", "What happens to a timer's callback?",
     "call stack: call stack|stack; slow work is handed off: browser api|web api|handed to|handed off|libuv|background|non-blocking|non blocking; a queue holds callbacks: queue; promises run before timers: microtask|promises run|before timers|before settimeout",
     "JavaScript runs one piece of code at a time on the call stack. Slow work such as timers and network calls is handed to the browser or Node, and the callback waits in a queue. "
     "When the stack is empty, the event loop takes the next callback. Microtasks from promises run before timer callbacks, so a resolved promise beats setTimeout with zero delay."),
    ("JavaScript", "What is the difference between == and === in JavaScript?", "Try comparing 0 with an empty string.",
     "== converts types: only value|only the value|values only|coerc|converts type|convert the type|type conversion|converts the|converts them; === also compares the type: type and value|value and type|same type|without convert|no conversion|strict; prefer ===: prefer|always use|by default|safer|avoid surpris",
     "The double equals operator converts the values to a common type before comparing, so 0 == '' is true. The triple equals operator is strict and is true only when type and value are the same. "
     "I use === by default because coercion hides bugs."),
    ("JavaScript", "How do async and await relate to promises, and how do you handle errors with them?", "Say what an async function returns.",
     "an async function returns a promise: returns a promise|return a promise|built on promise|syntax over promise|syntactic sugar; waits without blocking the thread: pause|without blocking|non-blocking|does not block|doesn't block; errors with try and catch: try|catch; run together with Promise.all: promise.all|parallel|same time|concurrent",
     "They are syntax built on promises. An async function always returns a promise, and await pauses that function without blocking the thread. A rejected promise throws at the await, so I wrap it in "
     "try and catch. When calls don't depend on each other I use Promise.all to run them at the same time."),
    ("TypeScript", "What does TypeScript add to JavaScript, and what does it not protect you from?", "Think about data that comes from an API.",
     "types checked before running: compile|static|before running|before the code runs|build time; better editor help and refactoring: autocomplete|refactor|editor; types are gone at run time: runtime|run time|erased|removed; outside data still needs validation: validat|api response|external data|zod",
     "TypeScript adds static types that are checked at compile time, so many mistakes show up before the code runs, and editors give better autocomplete and safer refactoring. "
     "The types are erased at runtime, so data from an API can still have the wrong shape and has to be validated."),
    ("React", "What is the difference between props and state in React?", "Who owns each one?",
     "props come from the parent: from the parent|from a parent|from parent|passed in|passed to|passed down; props are read-only: read-only|read only|cannot change|can't change|not modify|immutable; state belongs to the component: own data|owned by|managed inside|inside the component|local to|internal|component itself; a change causes a re-render: re-render|rerender|render again|renders again",
     "Props are passed down from the parent and are read-only for the child. State is owned by the component itself and changes over time through a setter. When state or props change, React "
     "re-renders the component. If two components need the same state, I move it up to their common parent."),
    ("React", "What is the useEffect hook for, and what mistakes do people make with it?", "Talk about when it runs again.",
     "side effects such as fetching: side effect|fetch|subscri|outside react|external system; the dependency array decides when it runs: dependenc; cleanup function: cleanup|clean up|unsubscribe|return a function; endless loops or stale values: infinite loop|endless|stale|missing depend",
     "useEffect syncs a component with something outside React, such as fetching data or a subscription. The dependency array controls when it runs again. It can return a cleanup function, for example to "
     "unsubscribe. Common mistakes are missing dependencies, which cause stale values, and setting state it depends on, which causes an infinite loop."),
    ("React", "Why does React ask for a key on list items, and why is the array index often a bad choice?", "Imagine the first item goes away.",
     "identifies each item between renders: identif|which item|track|match; lets React update only what changed: only what changed|efficient|reuse|minimal|reconcil|diff; index shifts when the list changes: reorder|insert|delet|remov|sort; wrong state or input stays with the wrong row: wrong|mixed up|state",
     "Keys let React identify each item between renders so it can reuse elements and update only what changed. If the list is sorted or an item is deleted, the indexes shift and React can match "
     "state to the wrong row, for example a half-typed input. A stable id from the data is the right key."),
    ("Node.js", "Node.js runs your code on a single thread. How does it serve many users, and what would block it?", "Separate waiting from calculating.",
     "non-blocking input and output: non-blocking|non blocking|asynchronous|async; event loop: event loop; heavy calculation blocks everyone: cpu|heavy|synchronous|long loop; move heavy work out: worker|cluster|queue|separate process|child process",
     "Node uses non-blocking I/O with an event loop, so while one request waits for the database it handles others. CPU-heavy work or synchronous file calls block the loop for everyone. "
     "I would move that to worker threads or a job queue, and run several processes to use all cores."),
    ("Java", "What is the difference between an interface and an abstract class in Java?", "Consider how many a class can use.",
     "a class can implement many interfaces: multiple interfaces|many interfaces|several interfaces|more than one interface; only one parent class: one abstract|single class|one class|only one|single inheritance; abstract classes hold state and constructors: field|constructor|instance variable|state; when to use which: contract|capability|share code|shared code|common code|default method",
     "A class can implement many interfaces but extend only one class. An abstract class can have instance fields, constructors and shared code. An interface describes a contract, and since Java 8 it can also "
     "have default methods. I use an interface for a capability and an abstract class when related classes share code and state."),
    ("Java", "How does a HashMap work inside, and why must equals and hashCode agree?", "Two different keys can land in the same place.",
     "the hash picks a bucket: bucket; collisions are possible: collision|collide|same bucket; equals finds the right key: equals is used|uses equals|then equals|equals to|calls equals|equals checks; equal objects need the same hash code: same hash|equal hash|same hashcode|not be found|can't find|cannot find|lookups fail",
     "HashMap uses hashCode to pick a bucket. Different keys can share a bucket, which is a collision, so it then uses equals to find the exact key. Equal objects must return the same hash code, otherwise "
     "a lookup goes to the wrong bucket and the entry is not found. Large buckets turn into trees, so lookups are constant time on average."),
    ("Java", "What does garbage collection do in Java, and can a Java program still leak memory?", "Think about objects nobody needs but something still points to.",
     "frees unreachable objects: unreachable|no longer referenced|not referenced|no references|unused objects|no longer reachable; happens automatically on the heap: automatic|heap; leaks happen when references are kept: still referenced|holds a reference|hold references|held by|keeps a reference|static collection|static map|listener|cache; tools or signs: heap dump|profiler|outofmemory|visualvm",
     "The collector automatically frees heap objects that are no longer reachable. A program can still leak if something keeps a reference to objects it doesn't need, such as a static map, a cache without a limit or a "
     "listener that is never removed. I would look for it with a heap dump and a profiler."),
    ("Spring Boot", "What is dependency injection in Spring, and why is constructor injection usually preferred?", "Who creates the objects?",
     "Spring creates and supplies the objects: container|spring creates|framework creates|inversion of control|ioc|beans; loose coupling: loose|coupl|swap|depends on an interface|interfaces; easier testing: test|mock; required and final fields: final|required|immutable|cannot be null|fail at startup",
     "The Spring container creates the beans and supplies them to classes that need them, instead of each class creating its own. That keeps coupling loose and lets tests pass in mocks. With constructor injection the "
     "dependencies are required and can be final, so a missing one fails at startup."),
    ("C++", "What is the difference between a pointer and a reference in C++, and what problem do smart pointers solve?", "Consider who frees the memory.",
     "a pointer can be null or point elsewhere: null|reassign|reseat|point to another|point elsewhere; a reference is bound once: alias|must be initiali|cannot be rebound|bound|another name; smart pointers free memory automatically: automatic|raii|leak|out of scope; types of smart pointer: unique_ptr|unique ptr|shared_ptr|shared ptr",
     "A pointer holds an address, can be null and can be reassigned. A reference is an alias that must be initialised and can't be rebound. Smart pointers use RAII to free memory automatically when they go out of scope, "
     "which prevents leaks. unique_ptr has one owner and shared_ptr counts its owners."),
    ("REST APIs", "What makes an HTTP method idempotent, and which methods should be?", "What happens if the client sends the same request twice?",
     "repeating gives the same result: same result|same effect|same state|repeated|repeating|no extra effect; GET, PUT and DELETE are: put|delete; POST is not: post; why it matters for retries: retry|retries|timeout|network failure|idempotency key",
     "An idempotent request has the same effect on the server whether it is sent once or many times. GET, PUT and DELETE should be idempotent, while POST usually is not because it creates something new. "
     "It matters because clients retry after a timeout. For payments I would use an idempotency key so a repeated POST does nothing extra."),
    ("REST APIs", "How would you choose HTTP status codes for an API? Give examples.", "Group them by who has to act.",
     "2xx for success: 200|201|204|2xx; 4xx for client mistakes: 400|404|422|4xx|client error; not signed in versus not allowed: 401|403; 5xx for server failures: 500|503|5xx|server error",
     "I use 200 for success and 201 when something is created. 4xx means the client must change the request: 400 or 422 for bad input, 401 when not signed in, 403 when signed in but not allowed, and 404 when it doesn't exist. "
     "5xx means the server failed, such as 500 or 503. A short error message goes in the body."),
    ("REST APIs", "How would you secure a public API?", "Go through identity, access, transport and abuse.",
     "check who is calling: authenticat|token|oauth|jwt|api key; check what they may access: authoriz|authoris|permission|own records|scope; HTTPS: https|tls|encrypt; rate limits: rate limit|throttl; validate input: validat|sanitiz|sanitis|parameteri",
     "I would serve it only over HTTPS and authenticate callers with short-lived tokens or API keys. Every request needs authorisation too, checking that the record belongs to that user. "
     "I would validate input, rate limit by user and address, keep secrets out of logs, and return errors that don't reveal internals."),
    ("Git", "What is the difference between git merge and git rebase?", "What does the history look like afterwards?",
     "merge keeps both histories: merge commit|preserves|keeps the history|keeps both|both histories|as it happened; rebase replays commits on a new base: replay|on top of|moves your commits|new base|rewrites; rebase gives a straight history: linear|straight|clean; don't rebase shared branches: shared|public|pushed|others",
     "Merge joins two branches with a merge commit and keeps the history as it happened. Rebase replays your commits on top of another branch, which gives a linear history but rewrites commits. "
     "So I rebase my own local work, and never a shared branch that others have pulled."),
    ("Git", "You committed a mistake and already pushed it to a shared branch. How do you undo it?", "Colleagues may already have pulled it.",
     "use git revert: revert; it adds a new commit: new commit|opposite commit|another commit; don't rewrite shared history: rewrit|force push|force-push|reset; tell the team or replace leaked secrets: tell|team|rotate|secret|pull request",
     "I would use git revert, which adds a new commit that undoes the change and keeps the history intact. I would avoid reset with a force push, because it rewrites history that others already have. "
     "I would tell the team, and if a password was committed I would rotate it, since it stays in the history."),
    ("HTML", "What is semantic HTML and why does it matter?", "Compare a page made only of div elements.",
     "elements describe meaning: meaning|describe|purpose; examples of elements: header|nav|article|main|button|section|footer; helps screen readers: screen reader|accessib|assistive; helps search engines or maintenance: search engine|seo|maintain|readable|easier to read",
     "Semantic HTML uses elements that describe their meaning, such as nav, main, article and button. Screen readers use them to move around the page, and a real button works with the keyboard without extra code. "
     "It also helps search engines and makes the markup easier to read and maintain."),
    ("CSS", "When would you use Flexbox and when CSS Grid?", "Think about how many directions you are laying out.",
     "Flexbox is for one direction: one dimension|one-dimension|single row|row or column|one direction|single axis|one axis; Grid is for rows and columns together: two dimension|two-dimension|rows and columns|both directions|both axes; an example: navbar|navigation|toolbar|gallery|dashboard|page layout|cards; they can be combined: combin|together|inside a grid|both in",
     "Flexbox lays items out in one dimension, a row or a column, so I use it for a navbar or a toolbar. Grid controls rows and columns together, so it suits a page layout or a card gallery. "
     "They combine well: a grid for the page and flex inside each card."),
    ("Microservices", "What do you gain and what do you pay when you split a monolith into microservices?", "Give both sides.",
     "independent deployment: independent|deploy separately|deployed separately|own release; separate scaling: scale; network and failure handling: network|latency|retry|circuit breaker|partial failure; harder data consistency: consisten|distributed transaction|own database|saga; more operations work: monitor|tracing|operat|complex",
     "Teams can deploy and scale each service independently, and choose what fits each one. The cost is that calls now cross the network, so you handle latency, retries and partial failure. Data is spread over "
     "several databases, so consistency is harder. You also need tracing and monitoring. For a small team a tidy monolith is often better."),
    ("Unit Testing", "What makes a good unit test, and when would you use a mock?", "Think about speed and trust.",
     "small, about one behaviour: one behaviour|one behavior|one thing|small|single; repeatable and independent: independent|isolated|repeatable|deterministic|same result; mock outside systems: network|database|external|third party|third-party|payment; not too many mocks: too many mocks|over-mock|overmock|implementation|real object|brittle",
     "A good unit test checks one behaviour, runs fast, and gives the same result every time, independent of other tests. I mock external things such as a payment provider or the network. "
     "I avoid mocking everything, because then the test only repeats the implementation and breaks on every refactor."),
    ("Unit Testing", "How do unit, integration and end-to-end tests differ, and how would you balance them?", "Think about cost and what each can catch.",
     "a unit test covers one piece alone: isolation|single function|one function|one piece|alone|one class; integration checks parts working together: together|between|real database|several parts; end-to-end follows a real user path: user flow|user journey|browser|whole system|real user|entire; many small, few large: pyramid|many unit|few end|mostly unit|fewer",
     "A unit test checks one function in isolation. An integration test checks parts working together, such as code with a real database. An end-to-end test follows a real user journey through the browser. "
     "I keep many unit tests, some integration tests and a few end-to-end tests for the most important paths, because those are slow and more fragile."),
    ("Test Automation", "Your automated browser tests fail now and then without a code change. How do you deal with that?", "Look for causes before adding retries.",
     "find timing problems: timing|race|wait; wait for a condition, not a fixed time: explicit wait|wait for the element|wait for a condition|auto-wait|fixed sleep|instead of sleep|hard-coded; stable selectors: selector|locator|test id|data-testid; separate test data: test data|shared state|own data|isolat; keep evidence: screenshot|trace|video|logs",
     "I would first look at traces and screenshots to find the cause, which is usually timing. I replace each fixed sleep with a wait for the element or condition, and use stable selectors such as a test id. "
     "Each test creates its own data so there is no shared state. Retries can keep the pipeline moving, but I still track and fix the flaky test."),
    ("Test Automation", "How do you decide which test cases to automate and which to keep manual?", "Think about how often each one runs.",
     "repeated regression checks: regression|repeat|often|every release|frequent; stable features: stable|rarely change; high risk or business critical: critical|risk|important|payment|login; keep exploratory and visual checks manual: explorat|usability|visual|look and feel|human",
     "I automate checks that are repeated every release, such as regression, on stable features with high business risk like login and payment. I keep exploratory and usability testing manual, because it needs human judgement. "
     "I also compare the time to write and maintain a script with the time it saves."),
    ("Docker", "What is the difference between a Docker image and a container?", "One is stored, the other is alive.",
     "an image is a read-only template: template|read-only|read only|blueprint|snapshot; built from a Dockerfile in layers: dockerfile|layer; a container is a running instance: running instance|instance of|running copy|runs the; data needs a volume: volume|persist|lost",
     "An image is a read-only template built in layers from a Dockerfile. A container is a running instance of that image with its own thin writable layer, and you can start many from one image. "
     "What a container writes is lost when it is removed, so data that must persist goes in a volume."),
    ("Docker", "How would you make a Docker image smaller and safer?", "Look at the base, the build steps and the user.",
     "small base image: slim|alpine|distroless|smaller base|small base|minimal; multi-stage build: multi-stage|multi stage|multistage; don't run as root: root|non-root; keep secrets and junk out: dockerignore|secret|unnecessary files; scan or pin versions: scan|pin|vulnerab|update",
     "I would start from a slim base image and use a multi-stage build so compilers stay out of the final image. A .dockerignore keeps junk and secrets out. The process runs as a non-root user. "
     "I pin versions, scan for vulnerabilities, and order the layers so dependencies are cached."),
    ("Kubernetes", "What are a pod, a deployment and a service in Kubernetes?", "Explain how they work with each other.",
     "a pod runs one or more containers: one or more containers|smallest unit|runs containers|group of containers|smallest deployable; a deployment keeps the wanted number running: replica|desired|number of pods; rolling updates and rollback: rolling|rollback|roll back; a service gives a stable address: stable|load balanc|single address|fixed address",
     "A pod is the smallest unit and runs one or more containers. A deployment keeps the desired number of pod replicas running and handles rolling updates and rollback. "
     "Pods come and go with new addresses, so a service gives them one stable address and balances traffic between them."),
    ("AWS", "How do S3, EC2 and Lambda differ, and what is each one good for?", "Storage, servers and functions.",
     "S3 stores files: object storage|stores objects|store files|stores files|static files|backups; EC2 is a virtual server you manage: virtual server|virtual machine|full control|you manage; Lambda runs code on events without servers: event|serverless|without managing|no servers; how you pay: pay|cost|billed|per request",
     "S3 is object storage for files, backups and static sites. EC2 is a virtual server where you have full control but also manage updates and scaling. Lambda runs code in response to events without managing servers, "
     "and you pay per request and run time, so it suits short, irregular jobs. It has a time limit, so long work needs something else."),
    ("AWS", "What is IAM in AWS and how do you apply least privilege?", "Think about people and programs separately.",
     "controls who can do what: who can|access to|identity|permissions; users, groups and roles: role; policies: polic; give only what is needed: only the|minimum|only what|smallest; avoid long-lived keys and use MFA: mfa|multi-factor|root account|temporary credential|access key",
     "IAM controls who can do what in an account through users, groups, roles and policies. Least privilege means each policy grants only the actions and resources needed. I give applications roles with temporary credentials "
     "instead of access keys, turn on MFA for people, and don't use the root account for daily work."),
    ("Linux", "A Linux server has become slow. How do you find out why?", "Go through each resource in turn.",
     "check processor and processes: top|htop|cpu|ps aux; check memory: memory|free|swap; check disk: df|disk|iostat|iotop; read the logs: log|journalctl|dmesg; look at network or recent changes: network|netstat|ss |recent change|deploy",
     "I start with top to see CPU, load and the busiest processes, and free for memory and swap. Then df and iostat show whether a disk is full or busy. I read the logs with journalctl, check network connections, "
     "and ask what changed recently, such as a deploy. I confirm the cause before restarting anything."),
    ("CI/CD", "Walk me through a CI/CD pipeline you would set up for a web application.", "From a push to users seeing the change.",
     "runs on every push or pull request: every push|each push|pull request|every commit|each commit; build and automated tests: tests|test suite|lint; build something deployable: artifact|artefact|image|package; staging before production: staging|approval|canary|gradual; roll back and monitor: rollback|roll back|monitor|health check",
     "Every pull request runs lint and tests. After merging, the pipeline builds one image and stores it, so the same artifact goes everywhere. It deploys to staging, runs a quick smoke test, and then goes to "
     "production after approval or gradually. Health checks and monitoring decide whether to roll back. Secrets stay in the pipeline's secret store."),
    ("Networking", "What happens when you type a web address into a browser and press Enter?", "Go step by step until the page appears.",
     "DNS finds the address: dns|name to an ip|ip address; TCP connection: tcp|handshake|quic; TLS for HTTPS: tls|ssl|certificate|encrypt; HTTP request and response: http request|sends a request|get request|server responds|response; the browser renders the page: render|draws|parses|dom",
     "The browser looks up the IP address with DNS, then opens a TCP connection to the server with a handshake. For HTTPS it sets up TLS and checks the certificate. It sends an HTTP request and the server responds with HTML. "
     "The browser parses it, requests CSS, scripts and images, and renders the page."),
    ("Networking", "Compare TCP and UDP and give a use for each.", "One of them checks that everything arrived.",
     "TCP is reliable and ordered: reliab|ordered|in order|guarantee|acknowledg|retransmi; TCP sets up a connection: connection|handshake; UDP has less overhead: faster|low latency|less overhead|lightweight|lower latency|no guarantee|connectionless; an example of each: video|voice|gaming|games|dns|web pages|file transfer|email",
     "TCP sets up a connection with a handshake and guarantees reliable, ordered delivery by acknowledging and resending data. It suits web pages, email and file transfer. UDP is connectionless and has less overhead but "
     "no guarantee of delivery, so it suits live video, voice, games and DNS lookups where speed matters more."),
    ("Networking", "What is a subnet mask, and how many usable hosts does a /26 network have?", "Count the bits left for hosts.",
     "separates network and host parts: network part|network portion|host part|host portion|network bits|host bits|which part; six host bits, 64 addresses: 64|six bits|6 bits|6 host bits|2^6; 62 usable hosts: 62; network and broadcast addresses are reserved: broadcast|reserved|minus 2|minus two|subtract",
     "A subnet mask shows which part of an IP address is the network part and which is the host part. A /26 leaves 6 host bits, so there are 64 addresses. The network address and the broadcast address are reserved, "
     "which leaves 62 usable hosts."),
    ("Cybersecurity", "What is SQL injection and how do you prevent it?", "Think about how the text in a search box reaches the database.",
     "input becomes part of the command: input is|user input|malicious|changes the query|part of the query|concatenat; parameterised queries: parameteri|prepared statement|placeholder|bind; limit database rights: least privilege|limited permission|minimum permission|database user; validate input or use an ORM: validat|orm|allow list|allowlist|whitelist",
     "It happens when user input is concatenated into a query, so an attacker can change what the query does and read or delete data. The main defence is parameterised queries, where values never become code. An ORM does this by "
     "default. I also validate input and give the database user minimum permissions to limit the damage."),
    ("Cybersecurity", "Explain hashing versus encryption. How should passwords be stored?", "Which one can be undone?",
     "hashing is one-way: one-way|one way|cannot be reversed|can't be reversed|not reversible|irreversib; encryption can be reversed with a key: with a key|with the key|decrypt|reversible|two-way|two way; passwords use a slow hash: bcrypt|argon2|scrypt|pbkdf2|slow hash; a unique salt: salt",
     "Hashing is one-way, so you can't get the original back. Encryption is reversible with a key, so it is for data you need to read again. Passwords should be stored with a slow hash such as Argon2 or bcrypt and a unique salt "
     "for each user, so the same password gives different hashes and precomputed tables don't work."),
    ("Cybersecurity", "How would you respond if a colleague clicked a phishing link and typed in their password?", "First stop the damage, then learn from it.",
     "contain it by resetting the password and sessions: reset|change the password|revoke|disable|sign out|lock; check what was accessed: logs|investigat|check for|what was accessed|suspicious; report it: report|security team|notify|inform|escalat; prevent the next one: mfa|multi-factor|two-factor|training|awareness|filter|block",
     "I would reset the password at once, revoke active sessions and isolate the device if anything was downloaded. Then I would report it to the security team and check the logs for unusual sign-ins or mail rules. "
     "I would block the link for everyone and warn others. Afterwards I would push for MFA and short training, without blaming the person."),
    ("Machine Learning", "What is overfitting, how do you notice it, and how do you reduce it?", "Compare two scores.",
     "learns noise and does badly on new data: noise|poorly on test|badly on test|poor on test|memori|new data|unseen|generali; good training score, poor validation score: validation|well on training|well on the training|high training|test set|test score|gap; simpler model or regularisation: regulari|simpler|prun|dropout|l1|l2; more data or cross-validation: more data|cross-validation|cross validation|augment|early stopping",
     "A model overfits when it learns the noise in the training data and does badly on unseen data. I notice it when the training score is high but the validation score is much lower. I reduce it with more data, a simpler model, "
     "regularisation, early stopping or dropout, and I use cross-validation to check that the improvement is real."),
    ("Machine Learning", "When is accuracy a misleading measure, and what would you use instead?", "Imagine 1 fraud in 1,000 payments.",
     "imbalanced classes: imbalance|unbalanced|skewed|rare; precision: precision; recall: recall|sensitivity; choice depends on the cost of each mistake: false positive|false negative|cost|f1|roc|pr curve",
     "Accuracy misleads with imbalanced classes. If 1 payment in 1,000 is fraud, a model that always says no is 99.9% accurate and useless. I would look at precision, which is how many alerts were right, and recall, which is "
     "how many frauds were found. Which matters more depends on the cost of a false positive and a false negative. F1 combines both."),
    ("Machine Learning", "How do supervised and unsupervised learning differ? Give an example of each.", "Look at what the data includes.",
     "supervised uses labelled data: label|known answer|known output|target; examples of prediction: classif|regression|spam|price|churn; unsupervised finds structure without labels: without label|no label|unlabel|structure|pattern; example of grouping: cluster|k-means|segment|pca|anomaly|dimension",
     "Supervised learning trains on labelled data to predict a known target, such as classifying spam or predicting a house price. Unsupervised learning has no labels and looks for structure, such as clustering customers into "
     "segments with k-means or reducing dimensions with PCA."),
    ("Machine Learning", "What is data leakage in a machine learning project and how do you prevent it?", "Think about what the model will know on the day you use it.",
     "the model sees information it won't have later: not available|won't have|future|information from|would not have|test data; results look better than they are: too good|optimistic|inflated|fails in production|unrealistic; split before preparing data: split first|split before|before scaling|before preprocessing|before fitting|only on the training; pipeline or time-based split: pipeline|time-based|by time|cross-validation",
     "Leakage is when training uses information that would not be available at prediction time, such as a future value or statistics from the test data. The score looks too good and then the model fails in production. I split first, "
     "fit scaling and encoding only on the training data inside a pipeline, and split by time when the data has dates."),
    ("Deep Learning", "What do activation functions do in a neural network, and why is ReLU so common?", "What would many layers be without them?",
     "add non-linearity: non-linear|nonlinear|non linear; without them layers collapse into one: single linear|one linear|just linear|only linear|same as one layer|collapse; cheap and keeps gradients: cheap|fast|simple to compute|vanishing|gradient; a weakness or alternative: dying|dead|leaky|gelu|sigmoid|softmax",
     "Activation functions add non-linearity. Without them, many layers would act as a single linear layer. ReLU is cheap to compute and helps against vanishing gradients, because its slope is 1 for positive inputs. "
     "A weakness is dead neurons that always output zero, which Leaky ReLU or GELU can reduce. Softmax is used at the output for classes."),
    ("LLM", "What is retrieval-augmented generation and why use it with a language model?", "How can a model answer from your own files?",
     "find relevant text first: retrieve|retrieving|search|relevant passage|relevant document|look up; embeddings or an index: embedding|vector|index|chunk; put that text in the prompt: in the prompt|as context|to the prompt|context to; fewer made-up answers and sources: hallucinat|made-up|made up|cite|source|up to date|private data",
     "It retrieves relevant passages first and gives them to the model as context in the prompt. Documents are split into chunks and indexed, often with embeddings in a vector store. The model can then answer from private or "
     "up to date data and cite sources, which reduces hallucination. The answer is only as good as the retrieval, so I test that separately."),
    ("LLM", "How would you check the quality and safety of an application built on a language model?", "It won't give identical answers every time.",
     "a set of test questions with expected answers: test set|evaluation set|eval|test questions|test cases|golden; check facts against sources: ground|sources|facts|hallucinat|correct; prompt injection: injection|jailbreak|untrusted; human review and monitoring: human|monitor|feedback|log; protect private data: privacy|personal data|private|sensitive",
     "I would keep an evaluation set of real questions with expected facts and run it on every change. Answers are checked against sources to catch hallucinations. I treat outside text as untrusted because of prompt injection, limit what "
     "the model may do, and keep sensitive data out. After launch I monitor feedback and have a human review samples."),
    ("Pandas", "How do you deal with missing values in a pandas DataFrame?", "What would you look at before you change anything?",
     "measure it first: isna|isnull|how many|count|percentage; drop: dropna|drop|remove; fill: fillna|fill|median|mean|impute; depends on the reason: why|reason|depend|random|meaning",
     "First I count them with df.isna().sum() and ask why they are missing, because a blank can carry meaning. If only a few rows are affected I may drop them with dropna. Otherwise I fill with fillna, using the median for skewed "
     "numbers or a separate category for text. I record what I did, since it can bias the result."),
    ("Data Analysis", "Sales dropped 15% last month. How would you analyse the reason?", "Make sure the number is right before you explain it.",
     "check the data first: data is correct|check the data|data quality|tracking|missing data|verify; compare with the right period: last year|season|previous month|trend|same month; break it down: break|segment|region|product|channel|category; split into traffic, conversion and value: conversion|traffic|orders|average order|visits; test the cause and recommend: hypothes|recommend|confirm|cause",
     "First I verify the data is complete and the definition didn't change. Then I compare with the same month last year to see whether it is seasonal. I break the drop down by region, product and channel, and split sales into traffic, "
     "conversion and average order value. That points to a cause, which I confirm with the team before I recommend an action."),
    ("Data Analysis", "How do you choose the right chart for your data?", "Name two or three chart types and what each is for.",
     "start from the message or audience: audience|message|question|reader|purpose; line for change over time: line; bar for comparing categories: bar; scatter for relationships: scatter|correlation|relationship; keep it simple and honest: simple|clutter|label|zero|mislead|pie",
     "I start from the question the audience has. A line chart shows change over time, a bar chart compares categories, and a scatter plot shows the relationship between two numbers. I avoid pie charts with many slices. "
     "I label things clearly, start bars at zero and remove clutter."),
    ("Excel", "How does VLOOKUP work, and why do many people now prefer XLOOKUP or INDEX and MATCH?", "Which column does it search?",
     "looks up a value and returns another column: return|matching row|another column|same row; searches only the first column: first column|leftmost|left-most|only to the right|look left; column number breaks when columns move: column number|insert|breaks|moved; exact match setting: exact|false|approximate",
     "VLOOKUP looks for a value in the first column of a range and returns a value from the same row in another column. It can't look left, and its fixed column number breaks when someone inserts a column. You also have to add FALSE for an "
     "exact match. XLOOKUP and INDEX with MATCH can look in any direction, and XLOOKUP matches exactly by default."),
    ("Excel", "What is a pivot table and when would you use one?", "Think of thousands of sales rows.",
     "summarises a large table: summar|aggregat|total; groups by rows and columns: group|rows and columns|by region|by month|category|drag; sum, count or average: sum|count|average; filter or refresh: filter|slicer|refresh|update",
     "A pivot table summarises a large table without formulas. You drag fields to group by rows and columns, for example sales by region and month, and show a sum, count or average. Filters and slicers let you explore it. "
     "It needs a refresh when the source data changes, and the source should be clean with one header row."),
    ("Power BI", "In Power BI, what is the difference between a measure and a calculated column?", "When is each one worked out?",
     "a column is stored for each row: each row|every row|row by row|row context|stored; a measure is calculated when shown: on the fly|query time|when the visual|at the time|filter context|when used; use measures for totals and ratios: total|ratio|sum|percentage|aggregat; effect on model size: memory|file size|model size|larger|bigger",
     "A calculated column is worked out for each row when the data is refreshed and stored, so it makes the model larger. A measure is calculated at query time in the filter context of the visual. I use measures for totals and ratios, "
     "and a calculated column when I need a value to slice or filter by."),
    ("Statistics", "What does a p-value tell you, and what does it not tell you?", "Start from the null hypothesis.",
     "chance of such data if there is no real effect: if the null|null hypothesis is true|assuming|no effect|by chance; compared with a threshold: 0.05|threshold|significance level|alpha; it is not the chance the null is true: not the probability|not the chance|does not tell|doesn't tell|not mean; size of the effect matters: effect size|size of the effect|practical|confidence interval|sample size",
     "A p-value is the probability of seeing data at least this extreme if the null hypothesis is true. We compare it with a significance level such as 0.05. It is not the probability that the null hypothesis is true, and it says nothing "
     "about how big the effect is. So I also report the effect size with a confidence interval."),
    ("ETL", "How would you design a daily data pipeline that can be run again safely?", "What if it stops halfway?",
     "running it twice gives the same result: idempotent|same result|no duplicates|without duplicat|upsert|merge; load only new or changed data: incremental|watermark|only new|changed; checks on data quality: quality|validat|row count|null check|checks; alerts and retries: alert|retry|retries|monitor|orchestrat|airflow; keep raw data: raw|staging|partition",
     "I would keep the raw data, load by date partition, and make each step idempotent by overwriting the partition or using a merge, so a rerun creates no duplicates. Loads are incremental with a watermark. Data quality checks such as "
     "row counts and null checks run before publishing. An orchestrator such as Airflow handles retries and alerts."),
    ("Embedded Systems", "What is an interrupt, and what should you keep in mind when writing the handler for one?", "Compare it with checking a pin again and again.",
     "hardware event pauses the normal program: hardware|event|signal|pauses|stops the|suspends; better than polling: poll|constantly checking|busy; keep the handler short: short|quick|flag|minimal|fast; volatile or protected shared data: volatile|atomic|critical section|shared|race; no blocking calls: block|delay|printf|malloc",
     "An interrupt is a signal, usually from hardware, that pauses the main program and runs a handler, so the processor doesn't waste time polling. The handler should be short: set a flag or store a byte, and do the work in the main loop. "
     "Shared variables must be volatile and protected against races, and the handler must not block or use delays."),
    ("Embedded Systems", "Compare UART, SPI and I2C.", "Count the wires and the devices.",
     "UART links two devices without a clock: asynchronous|no clock|without a clock|baud|point to point|two devices; SPI is fast with a select line per device: chip select|slave select|fast|full duplex|full-duplex|four wires|4 wires; I2C uses two wires: two wires|2 wires|two-wire|sda|scl; I2C uses addresses for many devices: address",
     "UART is asynchronous and links two devices that agree on a baud rate, such as a debug console. SPI has a clock and is fast and full duplex, but needs about four wires and a chip select for each device, so it suits displays and SD cards. "
     "I2C uses two wires, SDA and SCL, and gives each device an address, so many slow sensors can share the bus."),
    ("Embedded Systems", "What is an RTOS and when would you use one instead of a simple main loop?", "Picture a device that does several jobs at once.",
     "schedules tasks: schedul|tasks|threads; priorities and predictable timing: priorit|deadline|predictable|deterministic|real-time|real time; ways to share data safely: queue|semaphore|mutex; cost in memory and complexity: overhead|memory|complex|simple loop|priority inversion",
     "A real-time operating system such as FreeRTOS schedules tasks by priority with predictable timing. I would use one when several jobs have different deadlines, such as motor control, communication and a display. Tasks share data through queues "
     "and mutexes. It costs memory and adds complexity, such as priority inversion, so a small device is fine with a simple loop."),
    ("IoT", "Why is MQTT popular for IoT devices, and how does it work?", "Compare it with every device calling every other one.",
     "publish and subscribe: publish|subscrib|pub/sub; a broker in the middle: broker; topics: topic; light on network and battery: lightweight|small|low bandwidth|battery|overhead; delivery levels: qos|quality of service|at least once|retained|last will",
     "MQTT is a lightweight publish and subscribe protocol. Devices publish messages to topics on a broker, and anyone who subscribed to a topic receives them, so devices don't need to know each other. The headers are small, which suits weak "
     "networks and batteries. QoS levels set how strongly delivery is assured. I would run it over TLS with a login per device."),
    ("IoT", "How would you keep a connected device secure through its life?", "Think about the day it ships and five years later.",
     "unique credentials, no default passwords: default password|unique|certificate|own key|per device; encrypted communication: tls|encrypt|https|mqtts; signed remote updates: ota|over-the-air|over the air|firmware update|signed|updates; secure boot or key storage: secure boot|secure element|tpm|debug port|jtag; monitor or withdraw devices: monitor|revoke|segment|separate network|decommission",
     "Each device gets a unique certificate and no default password. All traffic uses TLS. Firmware updates are sent over the air and signed, and the device can roll back if one fails. Secure boot and a secure element protect the keys, and debug ports are closed. "
     "I would monitor devices, keep them on a separate network and be able to revoke one."),
    ("Robotics", "In ROS, what are nodes, topics and services?", "How do the parts of a robot's software share data?",
     "a node is a process with one job: process|program|one job|single task|executable; topics stream messages: publish|subscrib|stream; services are request and response: request|response|reply; example or long tasks with actions: sensor|camera|lidar|cmd_vel|cmd vel|odometry|navigation|action",
     "A node is a process with one job, such as reading a camera. Topics carry a stream of messages: one node publishes and others subscribe, which suits sensor data. A service is a request with a response, which suits a quick command such as resetting "
     "a counter. For long tasks such as navigation, ROS has actions that give feedback and can be cancelled."),
    ("Robotics", "How does a PID controller work, and what does each term do?", "Imagine a robot holding a straight line.",
     "works on the difference between target and actual: error|difference|setpoint|desired; proportional reacts to the present: proportional; integral removes a steady offset: integral|steady-state|steady state|accumulat; derivative damps overshoot: derivative|damp|overshoot|rate of change; tuning: tun|gain|ziegler|windup",
     "A PID controller works on the error between the setpoint and the measured value. The proportional term reacts to the current error. The integral term adds up past error and removes a steady-state offset. The derivative term reacts to the rate of "
     "change and reduces overshoot. I tune the gains step by step, and limit the integral to avoid windup."),
    ("Robotics", "How can a mobile robot work out where it is?", "No single source is perfect.",
     "odometry from wheels: odometry|encoder|wheel; it drifts over time: drift|accumulat|slip; other sensors such as lidar, camera or GPS: lidar|camera|gps|imu|landmark; combining sensors: kalman|fusion|fuse|combin|particle filter|amcl; building a map at the same time: slam|map",
     "Wheel encoders and an IMU give odometry, which is smooth but drifts as small errors and wheel slip add up. Lidar, cameras or GPS correct it against the world. A Kalman filter or particle filter combines these by how much each is trusted. "
     "If there is no map yet, SLAM builds one and finds the position at the same time."),
    ("Agile", "What are the main Scrum events and what is each one for?", "Follow one sprint from start to end.",
     "planning chooses the work: planning; a short daily meeting: daily|stand-up|standup|stand up; review shows the result: review|demo; retrospective improves how the team works: retro",
     "Sprint planning chooses a goal and the work for it. The daily scrum is a short meeting to adjust the plan and raise blockers. The sprint review shows the result to stakeholders and collects feedback. "
     "The retrospective is where the team picks one or two improvements to how it works."),
    ("Project Management", "Your project is going to miss its deadline. What do you do?", "Bad news gets worse with age.",
     "find the cause and what remains: cause|why|remaining|critical path|assess|re-estimate; tell stakeholders early: early|inform|tell|communicat|stakeholder|transparent; offer options on scope, time or people: scope|option|prioriti|resources|trade-off|extend; follow a new plan: new plan|revised|track|milestone|re-plan|replan",
     "I would first assess the cause and what remains on the critical path. Then I would tell stakeholders early, with options: cut scope, extend the date or add people where it truly helps, and the effect of each. "
     "Once they decide, I share a revised plan with short milestones and track it closely. Afterwards we look at why the estimate was off."),
    ("SEO", "Organic traffic to a website fell suddenly. How do you investigate?", "Go from the simplest explanation to the hardest.",
     "check tracking: tracking|analytics tag|measurement|analytics is; Search Console for pages and queries: search console|queries|impressions|clicks; technical causes: robots|noindex|crawl|index|redirect|site speed|sitemap; algorithm update or competitors: algorithm|core update|competitor; content or links: content|backlink|intent",
     "I would check that analytics tracking still works, then use Search Console to see which pages and queries lost clicks and when. Next come technical causes: a noindex tag, robots.txt, broken redirects after a release or slow pages. "
     "I compare the date with a Google algorithm update and look at competitors and content quality. Then I fix the biggest cause first."),
    ("PPC", "Your ad campaign has a high cost and few sales. What do you check and change?", "Go from the click to the purchase.",
     "search terms and negative keywords: search term|negative; bids and budget: bid|budget; ad relevance and targeting: relevan|targeting|audience|ad copy|click-through|ctr; landing page and conversion: landing page|conversion|product page|listing; measure with cost per sale: roas|acos|cpa|cost per|return on",
     "I would check conversion tracking, then read the search terms report and add negative keywords for clicks that never buy. I lower bids on weak targets and move budget to the ones that sell. Then I compare the ad copy with the landing page, "
     "because clicks without sales often mean the page doesn't match. I judge the change by CPA or ROAS over enough data."),
    ("Customer Support", "An angry customer says your product failed and wants a refund now. How do you handle the call?", "Feelings first, facts second.",
     "listen and stay calm: listen|calm|let them; show understanding: understand|apolog|sorry|empath|acknowledg; find the facts: ask|order|details|check|what happened; offer a solution within policy: solution|refund policy|policy|replace|option|offer; follow up or escalate: follow|escalat|record|note",
     "I would listen without interrupting, stay calm and acknowledge the problem with an apology. Then I ask for the order details and what happened. I explain the options within our policy, such as a replacement or a refund, and how long each takes. "
     "If it is beyond what I can approve I escalate it, and I follow up and record it so the product team knows."),
    ("Sales", "A prospect says your product is too expensive. How do you respond?", "Find out what expensive means to them.",
     "ask what they compare it with: ask|compared|comparing|what they|understand; bring it back to value: value|return|roi|benefit|saves; use evidence: case study|example|proof|customer|trial|demo; discuss terms before cutting the price: scope|terms|payment|package|plan|discount; agree a next step: next step|follow|walk away|meeting",
     "I would ask what they are comparing it with, because it may be budget, timing or doubt about the value. Then I link the price to the cost of their problem and show proof, such as a similar customer's result. If budget is the real limit, I change the "
     "scope or payment terms before I discuss a discount. We finish with a clear next step, or agree it isn't a fit."),
    ("Accounting", "How do the income statement, balance sheet and cash flow statement connect?", "Follow net profit through them.",
     "income statement shows profit over a period: revenue|expense|over a period|for a period; balance sheet is a point in time: point in time|assets|liabilit|on a date|equity; profit goes to retained earnings: retained earning; cash flow starts from profit and explains cash: starts with net|starts from net|change in cash|adjust|non-cash|depreciation|working capital",
     "The income statement shows revenue minus expenses over a period. Net profit goes into retained earnings on the balance sheet, which shows assets, liabilities and equity at a point in time. The cash flow statement starts with net profit, adjusts for "
     "non-cash items such as depreciation and for working capital, and its closing cash equals the cash on the balance sheet."),
]

TECHNICAL = [{"id": _id("t", text), "type": "technical", "skill": skill, "text": text, "hint": hint, "points": points(spec), "model": model}
             for skill, text, hint, spec, model in _TECHNICAL]

# Asked when a user's field has no questions above. {skill} is one of their skills or one the job wants.
_OWN = "[Say this in your own words, with a true example.]"
SKILL_USED = {
    "text": "How have you used {skill} in real work or in a project?", "hint": "Name the task, what you did and what came out of it.",
    "points": points("where you used it: project|company|client|college|internship|team|at my|in my|for a; what you did yourself: i built|i used|i created|i set up|i wrote|i made|i did|i managed|i handled|i ran|i designed|i analysed|i analyzed;"
                     "a problem or a choice you made: because|problem|issue|challenge|instead|decid|chose; what came out of it: result|reduced|increased|improved|saved|deliver|learned|learnt|%"),
    "model": "I used {skill} at [place] to [task]. The hard part was [problem], so I [what you did and why]. As a result, [what changed, with a number if you have one]. " + _OWN}
SKILL_MISSING = {
    "text": "This job asks for {skill}, which isn't on your profile. What do you know about it, and how would you get up to speed?",
    "hint": "Be honest about your level. A clear plan is a good answer.",
    "points": points("what it is for: used for|used to|is a|it is for|helps|lets you|allows; honest about your level: haven't|have not|not used|new to|beginner|basic|i have used|i know;"
                     "something close that you have done: similar|worked with|experience|project|i used|i built|related; a plan with steps: learn|course|documentation|docs|practice|practise|tutorial|build a|week|month"),
    "model": "I haven't used {skill} at work yet. I know it is used for [purpose], and I have done something close with [related skill]. To get up to speed I would [first step], then build [small project] within [time]. " + _OWN}
GENERAL = [{"id": _id("g", text), "type": "technical", "skill": "", "text": text, "hint": hint, "points": points(spec), "model": model + " " + _OWN, "own": True}
           for text, hint, spec, model in [
    ("Which tool or method in your field do you know best, and how did you learn it?", "Show depth with one example.",
     "name it and what it does: used for|used to|is a|helps|lets; how you learned: learn|course|practice|practise|taught|training|documentation; an example from your work: example|project|client|company|i used; a limit it has: limit|however|but|not good|weak|drawback",
     "The one I know best is [tool], which is used for [purpose]. I learned it by [how]. For example, [what you did]. Its limit is [weak point], and then I use [other option]."),
    ("How do you make sure your work is correct before you hand it over?", "Describe your real routine.",
     "check against what was asked: requirement|asked for|brief|expected|checklist; review by yourself or others: review|colleague|double-check|double check|second pair|peer; test with real cases: test|sample|example|compare; fix and learn from errors: mistake|error|fix|improve|next time",
     "I start by comparing the work with what was asked, using a checklist. Then I test it with [real cases] and ask [person] to review the risky parts. When I find a mistake I [how you prevent it next time]."),
    ("How do you keep your knowledge in your field up to date?", "Mention something you learned recently.",
     "sources you follow: read|blog|newsletter|course|book|documentation|podcast|community; you practise it: practice|practise|try|project|build|apply; something recent: recent|last month|this year|currently|now; how it helped: helped|useful|improve|saved|result",
     "I follow [sources] and try new things in [small project]. Recently I learned [topic], and it helped me to [result]."),
    ("Explain a hard concept from your field to someone who has never worked in it.", "Use everyday words and a comparison.",
     "what it is in plain words: means|is when|is a|basically|simply; a comparison: like|imagine|think of|similar to; why it matters: because|important|so that|matters|helps; an example: for example|example|for instance|say you",
     "[Concept] is [plain meaning]. Think of it as [everyday comparison]. It matters because [reason]. For example, [short example]."),
    ("What information do you need before you start a new task?", "Think about what goes wrong when you don't ask.",
     "the goal: goal|purpose|why|outcome; the deadline and priority: deadline|when|priorit; limits and resources: budget|resource|tool|access|limit|constraint; who decides or checks: who|approve|stakeholder|manager|review",
     "I ask about the goal and how we will know it worked, the deadline and its priority, the limits such as budget or tools, and who approves the result. Then I repeat it back in a short message."),
    ("Two urgent tasks arrive at the same time. How do you decide what to do first?", "Give a rule and an example.",
     "compare impact and urgency: impact|urgent|important|priorit|affect|critical; ask or agree with others: ask|manager|agree|talk|discuss; tell people what will wait: inform|tell|communicat|let them know|update; an example: example|once|last|when i",
     "I compare the impact of a delay in each one and how long each takes. If it isn't clear I ask [manager] to agree the order, and tell the other person when to expect theirs. For example, [your example]."),
]]

# "star" questions want a story. The others list their own points.
_HR = [
    ("Tell me about yourself.", "Present, past, future. About a minute and a half.",
     "what you do now: i am|i'm|currently|i work|student|graduate|fresher; relevant experience or projects: experience|worked|project|built|internship|studied|degree; a strength or result: result|strength|good at|achiev|improved|led|skill|deliver; why this role: looking for|interested|excited|this role|next step|want to|opportunity",
     "I am a [role or student] with experience in [area]. Recently I [project or job, with one result]. I am good at [strength that this job needs]. Now I am looking for [what you want], which is why this role interests me."),
    ("Why do you want to work here?", "Link one fact about the company to something you want.",
     "something specific about the company: product|customers|mission|your team|company is|market|culture|technology; what the role lets you do: role|work on|position|responsib; what you bring: experience|skill|i can|contribute|background; where you want to grow: learn|grow|career|long term|future",
     "I have followed [specific product or fact about the company]. This role would let me work on [part of the job], where I can use my experience in [skill]. I also want to grow in [area], and I can see that here."),
    ("What is your greatest strength?", "Pick one that this job needs and prove it.",
     "name one strength: strength|good at|strong|best at; proof from real work: example|when i|project|at my|once|last; the result: result|improved|reduced|increased|saved|faster|percent|cut|deliver|feedback|on time; link to this job: this role|this job|here|your team|position",
     "My main strength is [one strength]. For example, when I [situation], I [what you did] and [result]. It would help in this role because [link to the job]."),
    ("What is your biggest weakness?", "A real one, and what you do about it.",
     "a real weakness: weakness|struggle|difficult|tend to|not good|hard for me|used to; you noticed its effect: realised|realized|noticed|feedback|affected|slow|because; what you do about it: now i|started|working on|practice|practise|i use|set|learn; progress so far: better|improved|since then|progress|last",
     "I tend to [real weakness that is not essential for the job]. I noticed it when [effect]. Now I [specific habit], and since then [progress you can show]."),
    ("Why are you leaving your current job, or looking for a new one?", "Stay positive and look forward.",
     "a forward-looking reason: looking for|next step|grow|learn|challenge|opportunity|new; something good about the present: learned|learnt|grateful|enjoyed|good|valuable; what this role offers: this role|this position|here|your company|your team",
     "I have learned [something real] in my current place and I am grateful for that. I am now looking for [next step], and this role offers it because [reason]."),
    ("Where do you see yourself in five years?", "Show direction without naming someone's job title.",
     "skills you want to build: skill|learn|expert|deep|master; more responsibility: responsib|lead|mentor|own|senior; how it fits this company: here|this company|this role|your team|with you; steps to get there: first|start|then|by|course|project",
     "First I want to become really good at [core skill of the role]. Then I would like more responsibility, such as [leading a project or mentoring]. This role fits because [link]."),
    ("What salary do you expect?", "Give a researched range and stay open.",
     "a range or a number: range|between|lakh|lpa|per year|per month|around|k ; what it is based on: research|market|experience|based on|similar roles; open to the full package: flexible|open|package|benefits|discuss|negotia; ask what is budgeted: budget|what range|could you share|can you share",
     "Based on my experience and what similar roles pay, I expect between [low] and [high]. I am open to discussing the full package. Could you share the range budgeted for this role?"),
    ("Why should we hire you?", "Match two things they need with proof.",
     "what they need: you need|this role|the job|requires|looking for|your team; your matching skills: experience|skill|i can|i have|knowledge; proof: example|project|built|result|deliver|improved|reduced|increased|saved|faster|percent|cut ; how you work: learn|reliable|team|responsib|motivat",
     "You need someone who can [need from the job]. I have done that in [project or job], where [result]. I also [way of working], so I can contribute from [realistic time]."),
    ("Tell me about a time you had to meet a tight deadline.", "Say how you chose what to do first.", "star", ""),
    ("Tell me about a time you disagreed with a teammate. What happened?", "Show respect for the other side.", "star", ""),
    ("Describe a mistake you made at work or in your studies and what you did next.", "Own it. End with what you changed.", "star", ""),
    ("Tell me about a time you took the lead without being asked.", "A small example is fine.", "star", ""),
    ("Describe a time you had to learn something new very quickly.", "Say how you learned, not only that you did.", "star", ""),
    ("Tell me about an achievement you are proud of.", "Why was it hard?", "star", ""),
    ("Tell me about a time you received difficult feedback.", "What changed afterwards?", "star", ""),
    ("Describe a time you had to decide without having all the information.", "Explain how you limited the risk.", "star", ""),
    ("Tell me about a time you helped someone who was struggling.", "Keep the focus on what you did.", "star", ""),
    ("Describe a time when priorities changed in the middle of your work.", "How did you adjust?", "star", ""),
    ("Tell me about a time you improved the way something was done.", "Compare before and after.", "star", ""),
]
STAR_MODEL = ("At [place], [what was going on]. I was responsible for [your task]. I [first action], then [second action], because [reason]. "
              "As a result, [what changed, with a number if you have one]. I learned [lesson].")
HR = [{"id": _id("h", text), "type": "hr", "skill": "", "text": text, "hint": hint, "own": True,
       **({"star": True, "points": [], "model": STAR_MODEL} if spec == "star" else {"points": points(spec), "model": model})}
      for text, hint, spec, model in _HR]

# {name} is a project or job from the user's own profile, {line} is a line they wrote about it.
_PROJECT = [
    ("Walk me through {name}. What was the problem and what did you do?", "Problem, your part, result.", "star", ""),
    ("What was the hardest problem you faced in {name}, and how did you solve it?", "One problem in depth is better than three in passing.", "star", ""),
    ("What was your own contribution to {name}, and what did others do?", "Say I for your work and we for the team's.",
     "your part: i built|i wrote|i designed|i was responsible|my part|my role|i did|i created|i handled|i worked|i led|i developed; what others did: team|others|colleague|we|teammate|alone|by myself; how you worked together: together|review|meeting|git|discuss|shared|split; what came of it: result|finished|deliver|launched|used by|improved|on time",
     "In {name} I was responsible for [your part]. [Others] did [their part]. We worked together through [how]. The result was [outcome]."),
    ("Why did you choose the tools or approach you used in {name}?", "Name one option you rejected.",
     "what you chose: i chose|we chose|i used|we used|picked|selected|decided; the reason: because|reason|since|needed|suit|easier; an alternative you looked at: instead|alternative|other option|compared|rather than|considered; a downside you accepted: trade-off|downside|drawback|but|however|cost",
     "For {name} I used [tool] because [reason tied to the need]. I considered [alternative], but [why not]. The downside was [cost], and I accepted it because [reason]."),
    ("If you started {name} again today, what would you do differently?", "Pick something real that you learned.",
     "something specific to change: i would|would have|instead|next time; why: because|problem|slow|difficult|mistake|issue; what you learned: learn|realised|realized|understood|now i know; what you would keep: keep|worked well|still use|same",
     "I would [specific change], because in {name} [what went wrong]. I learned [lesson]. I would keep [what worked well]."),
    ("How did you test {name} or make sure it worked properly?", "Include what you checked by hand.",
     "how you tested: test|checked|manual|pytest|trial|measured; real or unusual cases: edge|real data|users|sample|invalid|different; a fault you found: found|bug|error|issue|failed; what you did about it: fixed|changed|solved|corrected|improved",
     "I checked {name} with [kind of test] and [real data or users]. That showed [problem], so I [fix]. Next time I would also test [case]."),
]
PROJECT = [{"id": _id("p", text), "type": "project", "skill": "", "text": text, "hint": hint, "own": True,
            **({"star": True, "points": [], "model": STAR_MODEL} if spec == "star" else {"points": points(spec), "model": model})}
           for text, hint, spec, model in _PROJECT]
PROJECT_LINE = {"id": "pl", "type": "project", "skill": "", "text": 'Your profile says: "{line}" How did you do that, and how do you know it worked?',
                "hint": "Give the steps and the evidence.", "own": True, "star": True, "points": [], "model": STAR_MODEL}
_ANY = "a project you know well"
PROJECT_GENERAL = [{"id": _id("p", q["text"] + _ANY), **{k: v for k, v in q.items() if k != "id"},
                    "text": q["text"].replace("{name}", _ANY), "model": q["model"].replace("{name}", "[your project]")} for q in PROJECT] + [
    {"id": _id("p", text), "type": "project", "skill": "", "text": text, "hint": hint, "own": True, "star": True, "points": [], "model": STAR_MODEL}
    for text, hint in [
        ("Tell me about a project that didn't go as planned.", "What did you do when you noticed?"),
        ("Describe a time you had to change your design or plan because of feedback.", "Whose feedback was it?"),
        ("Tell me about a project where you worked with people from another field.", "How did you avoid misunderstandings?"),
        ("Tell me about the most useful thing you have made. Who used it?", "Real users are the best evidence."),
        ("Describe a time you found and fixed a serious fault in something you were building.", "How did you find the cause?"),
        ("Tell me about a project you finished with very little time or money.", "What did you leave out, and why?"),
        ("Describe a project where you had to read or repair someone else's work.", "How did you get to understand it?"),
        ("Tell me about a time you had to explain your project to someone who isn't technical.", "How did you know they understood?"),
        ("Describe a project you handed over to someone else.", "What did you leave them with?"),
    ]]

# (topic, question, options, correct option, worked explanation)
_APTITUDE = [
    ("Percentages", "A shirt priced at Rs 800 is sold at a 15% discount. What does it cost?", "Rs 640|Rs 680|Rs 720|Rs 785", "Rs 680",
     "15% of 800 is 120. 800 - 120 = 680."),
    ("Percentages", "A price rises by 20% and then falls by 20%. What is the overall change?", "No change|4% decrease|4% increase|2% decrease", "4% decrease",
     "Start with 100. After the rise it is 120. 20% of 120 is 24, so it falls to 96, which is 4% less than 100."),
    ("Ratios", "Rs 720 is shared between A and B in the ratio 4:5. How much does B get?", "Rs 320|Rs 360|Rs 400|Rs 450", "Rs 400",
     "There are 4 + 5 = 9 parts, so one part is 720 / 9 = 80. B gets 5 x 80 = 400."),
    ("Averages", "The average of 5 numbers is 18. When one number is removed, the average of the rest is 16. Which number was removed?", "18|22|24|26", "26",
     "The total was 5 x 18 = 90. The other four add up to 4 x 16 = 64. 90 - 64 = 26."),
    ("Time and work", "A finishes a job in 12 days and B in 18 days. How long do they need together?", "6 days|7.2 days|7.5 days|15 days", "7.2 days",
     "Each day they do 1/12 + 1/18 = 5/36 of the job. 36 / 5 = 7.2 days."),
    ("Time and work", "One pipe fills a tank in 6 hours and another empties it in 9 hours. Both are open. How long does an empty tank take to fill?", "3 hours|12 hours|15 hours|18 hours", "18 hours",
     "Each hour the tank gains 1/6 - 1/9 = 1/18, so it takes 18 hours."),
    ("Speed and distance", "A train 150 m long runs at 54 km/h. How long does it take to pass a pole?", "8 seconds|10 seconds|12 seconds|15 seconds", "10 seconds",
     "54 km/h is 54 x 5/18 = 15 m/s. 150 / 15 = 10 seconds."),
    ("Speed and distance", "A train 120 m long crosses a platform 180 m long in 15 seconds. What is its speed?", "54 km/h|60 km/h|72 km/h|80 km/h", "72 km/h",
     "It covers 120 + 180 = 300 m in 15 seconds, which is 20 m/s. 20 x 18/5 = 72 km/h."),
    ("Speed and distance", "You drive to a town at 40 km/h and return by the same road at 60 km/h. What is your average speed?", "45 km/h|48 km/h|50 km/h|52 km/h", "48 km/h",
     "Take 120 km each way: 3 hours there and 2 hours back. 240 km in 5 hours is 48 km/h."),
    ("Profit and loss", "An item bought for Rs 500 is sold for Rs 575. What is the profit percentage?", "13%|15%|17.5%|75%", "15%",
     "The profit is 75. 75 / 500 = 0.15, which is 15%."),
    ("Profit and loss", "Selling a chair for Rs 1,080 gives a 10% loss. What did it cost?", "Rs 1,170|Rs 1,188|Rs 1,200|Rs 1,250", "Rs 1,200",
     "1,080 is 90% of the cost. 1,080 / 0.9 = 1,200."),
    ("Interest", "What is the simple interest on Rs 5,000 at 8% a year for 3 years?", "Rs 400|Rs 1,000|Rs 1,200|Rs 1,298", "Rs 1,200",
     "5,000 x 8 / 100 = 400 a year. 400 x 3 = 1,200."),
    ("Interest", "What is the compound interest on Rs 10,000 at 10% a year for 2 years, compounded yearly?", "Rs 2,000|Rs 2,100|Rs 2,200|Rs 12,100", "Rs 2,100",
     "10,000 x 1.1 x 1.1 = 12,100. The interest is 12,100 - 10,000 = 2,100."),
    ("Probability", "Two fair dice are rolled. What is the probability that the total is 8?", "1/6|5/36|1/9|7/36", "5/36",
     "The pairs are (2,6), (3,5), (4,4), (5,3) and (6,2). That is 5 of 36 outcomes."),
    ("Probability", "A bag has 3 red and 5 blue balls. Two are drawn without putting the first back. What is the probability that both are red?", "3/28|9/64|1/8|3/8", "3/28",
     "3/8 x 2/7 = 6/56 = 3/28."),
    ("Series", "What comes next: 2, 6, 12, 20, 30, ?", "36|40|42|44", "42", "The differences are 4, 6, 8, 10, so the next one is 12. 30 + 12 = 42."),
    ("Series", "What comes next: 3, 5, 9, 17, 33, ?", "49|57|65|66", "65", "The differences double: 2, 4, 8, 16, 32. 33 + 32 = 65."),
    ("Arrangements", "In how many different ways can the letters of LEVEL be arranged?", "20|30|60|120", "30",
     "There are 5 letters, with L twice and E twice. 5! / (2! x 2!) = 120 / 4 = 30."),
    ("Arrangements", "In how many ways can you choose 3 people from 7?", "21|35|42|210", "35", "7 x 6 x 5 / (3 x 2 x 1) = 210 / 6 = 35."),
    ("Ages", "A father is 4 times as old as his son. In 20 years he will be twice as old. How old is the father now?", "32|36|40|48", "40",
     "Let the son be s. 4s + 20 = 2(s + 20), so 2s = 20 and s = 10. The father is 40."),
    ("Numbers", "What is the highest common factor of 48 and 180?", "6|12|16|24", "12", "48 = 2^4 x 3 and 180 = 2^2 x 3^2 x 5. The shared part is 2^2 x 3 = 12."),
    ("Numbers", "Three bells ring every 6, 8 and 12 minutes. They ring together at 9:00. When do they next ring together?", "9:12|9:24|9:36|9:48", "9:24",
     "The lowest common multiple of 6, 8 and 12 is 24, so after 24 minutes."),
    ("Calendar", "Today is Wednesday. Which day will it be in 100 days?", "Wednesday|Thursday|Friday|Saturday", "Friday", "100 = 14 x 7 + 2, so it is 2 days after Wednesday."),
    ("Reasoning", "If CAT is written as DBU, how is DOG written?", "CNF|EPH|EPG|FQI", "EPH", "Each letter moves one place forward: D to E, O to P, G to H."),
    ("Speed and distance", "A boat moves at 12 km/h in still water and the stream flows at 3 km/h. How long does it take to go 45 km downstream?", "3 hours|3.75 hours|4 hours|5 hours", "3 hours",
     "Downstream speed is 12 + 3 = 15 km/h. 45 / 15 = 3 hours."),
    ("Mixtures", "40 litres of a mixture has milk and water in the ratio 3:1. How much water must be added to make the ratio 3:2?", "5 litres|8 litres|10 litres|15 litres", "10 litres",
     "There are 30 litres of milk and 10 of water. For 3:2 the water must be 20 litres, so add 10."),
    ("Clocks", "What is the smaller angle between the hands of a clock at 3:30?", "60 degrees|75 degrees|90 degrees|105 degrees", "75 degrees",
     "The hour hand is at 3.5 x 30 = 105 degrees and the minute hand at 180. 180 - 105 = 75."),
    ("Data reading", "Sales were 120 units in January, 150 in February and 180 in March. By what percentage did they grow from January to March?", "30%|33.3%|50%|60%", "50%",
     "The increase is 180 - 120 = 60. 60 / 120 = 0.5, which is 50%."),
    ("Reasoning", "You walk 3 km north and then 4 km east. How far are you from the start in a straight line?", "1 km|5 km|6 km|7 km", "5 km",
     "The two legs form a right angle. The square root of 9 + 16 is 5."),
]
APTITUDE = [{"id": _id("a", text), "type": "aptitude", "skill": topic, "text": text, "options": options.split("|"), "correct": correct, "model": why}
            for topic, text, options, correct, why in _APTITUDE]

_CODING = [
    ("Arrays", "Given a list of numbers and a target, return the positions of two numbers that add up to the target.", "Checking every pair works. What would be faster?",
     "store numbers already seen: hash map|hashmap|dict|map|seen|{}; look for the difference: target -|target minus|complement|difference; handle no answer or duplicates: no answer|none|null|empty|duplicate|[]; linear time: o(n)|linear|one pass|single pass|once",
     "Loop once and keep a dictionary of number to position. For each number, check whether target minus the number is already in the dictionary. If it is, return both positions, otherwise store the number. "
     "Return None when there is no pair. This takes O(n) time and O(n) space, against O(n^2) for checking every pair."),
    ("Strings", "Check whether a sentence is a palindrome, ignoring spaces, punctuation and capitals.", "Clean first, then compare.",
     "remove other characters: isalnum|only letters|letters and digits|letters and numbers|alphanumeric|regex|re.sub|replace|filter|remove; same case: lower|upper; compare from both ends or reversed: revers|two pointer|both ends|[::-1]|left; empty text: empty|len|length",
     "Keep only letters and digits, change them to lower case, then compare the text with its reverse, or use two pointers from both ends moving inwards. An empty text counts as a palindrome. Both take O(n) time; "
     "two pointers need no extra copy."),
    ("Basics", "Print the numbers 1 to 100, but Fizz for multiples of 3, Buzz for multiples of 5 and FizzBuzz for both.", "What do you do with 15?",
     "loop over the numbers: loop|for |while|range; use the remainder: modulo|remainder|mod|%; check both first: 15|both first|first check both|and; print the number otherwise: else|otherwise",
     "Loop from 1 to 100. First check whether the number divides by 15, because that covers both 3 and 5, and print FizzBuzz. Then check 3 and 5 separately with the remainder. Otherwise print the number."),
    ("Arrays", "Return the items that appear more than once in a list, each only once.", "What do you need to remember as you go?",
     "a set or counts: set|counter|dict|hash|count; one loop: loop|for |each; avoid repeats in the output: once|set|not in|unique|> 1|more than one; linear time: o(n)|linear|sort",
     "Loop over the list and count each item in a dictionary, then return the items whose count is more than one. Another way is one set for seen items and another set for duplicates. Both take O(n) time and space. "
     "Sorting first saves memory but takes O(n log n)."),
    ("Dynamic programming", "Find the largest sum of a run of neighbouring numbers in a list that can hold negatives.", "What do you decide at each number?",
     "keep a running sum: running|current|cur; start again when it is better: max|maximum of|larger of|start again|restart|reset|start fresh; remember the best: best|maximum so far|max so far|largest so far|result; all-negative lists: negative|first element|nums[0]|first number; linear time: o(n)|linear|kadane",
     "Use Kadane's algorithm. For each number, the current sum is the maximum of that number alone and the current sum plus the number. Keep the best value seen so far. Start both with the first number so a list with only negative values works. It takes O(n) time and O(1) space."),
    ("Stacks", "Check whether the brackets (), [] and {} in a text are balanced.", "The last one opened must be closed first.",
     "use a stack: stack; push opening ones: push|append|add; match closing ones: pop|match|top|pair; stack empty at the end: empty|not stack|len|size",
     "Go through the text with a stack. Push every opening bracket. For a closing bracket, pop the stack and check that it is the matching type; if the stack is empty or the type differs, return false. "
     "At the end the stack must be empty. This takes O(n) time."),
    ("Linked lists", "Reverse a singly linked list.", "Which link would you lose?",
     "keep the next node: next; previous pointer: prev; point each node backwards: node.next = prev|current.next = prev|cur.next = prev|point back|points back|point to the previous|link to previous|reverse the link; return the new head: return|new head; constant extra space: o(1)|in place|constant",
     "Keep two pointers, previous and current. For each node, save its next node, make the current node point to the previous one, then move both forward. When current is null, return previous as the new head. It takes O(n) time and O(1) space."),
    ("Arrays", "Merge two sorted lists into one sorted list.", "Use the fact that both are already in order.",
     "two pointers: pointer|index|i = 0|i, j|front; take the smaller one: smaller|less than|<|min; add what is left: remaining|leftover|rest|extend|left over; linear time: o(n|linear|m + n",
     "Use one pointer for each list. Compare the two front values, add the smaller one to the result and move that pointer. When one list ends, extend the result with the rest of the other. It takes O(n + m) time."),
    ("Searching", "Find a value in a sorted list quickly. Return its position or -1.", "Use the fact that it is in order.",
     "low and high limits: low|left|start|lo ; look at the middle: mid; move the correct limit: + 1|- 1|half|right half|left half|discard; not found: -1|not found; logarithmic time: o(log|logarithm|log n",
     "Use binary search. Keep a low and a high limit and look at the middle value. If it is the target, return its position. If it is too small, set low to mid + 1, otherwise set high to mid - 1. When low passes high, return -1. It takes O(log n) time."),
    ("Strings", "Check whether two words are anagrams of each other.", "The order of the letters doesn't matter.",
     "compare letter counts or sorted letters: count|sort|frequenc; different lengths: len|length|size; capitals or spaces: lower|case|space|upper; cost of the method: o(n|linear|log",
     "If the lengths differ, return false. Then count the letters of both words and compare the counts, or sort both and compare. Counting takes O(n) time and sorting O(n log n). I would ask whether case and spaces matter and convert to lower case first."),
    ("Recursion", "Return the nth Fibonacci number. Why is the simple recursive version slow?", "How often is the same value worked out?",
     "base cases: base case|n < 2|n <= 1|if n|0 and 1; repeats the same work: repeat|exponential|again|2^n|recalculat|overlapping; loop or remember results: memo|cache|loop|iterat|dynamic|for ; linear time: o(n)|linear",
     "The base cases are 0 and 1. The simple recursion calculates the same values again and again, so it takes exponential time. Memoisation fixes that, or a loop that keeps only the last two values, which takes O(n) time and O(1) space."),
    ("Arrays", "Find the second largest different value in a list without sorting it.", "What do you need to remember as you go?",
     "keep largest and second: largest|first|max1|highest|max; update both in one loop: loop|for |one pass|each; skip equal values: distinct|duplicate|equal|not equal|!=|<; too few values: none|null|fewer than two|less than two|empty|only one|len",
     "Loop once and keep the largest and the second largest. If a value is larger than the largest, the old largest becomes the second. If it is between them and not equal, it becomes the second. "
     "Return None when there are fewer than two distinct values. It takes O(n) time."),
    ("Text", "Count how often each word appears in a text and return the 3 most common.", "What should count as the same word?",
     "split into words: split|findall|token|regex; clean the words: lower|punctuation|strip; count with a dictionary: counter|dict|hash|map|count; pick the top 3: most_common|most common|sort|heap|top",
     "Change the text to lower case, split it into words without punctuation, and count them in a dictionary, or a Counter in Python. Then take the 3 most common by sorting the counts or using a heap. I would ask how ties should be handled."),
    ("SQL", "Write a query that returns the second highest different salary from a table employees(id, name, salary).", "What if two people share the top salary?",
     "find the maximum or rank: max|dense_rank|dense rank|rank|order by|limit; leave out the top one: <|less than|below|= 2|offset|not in|rank 2; treat equal salaries as one: distinct|dense_rank|dense rank|max; no second value: null|no second|only one|empty",
     "SELECT MAX(salary) FROM employees WHERE salary < (SELECT MAX(salary) FROM employees); This ignores ties at the top and returns NULL when there is no second value. DENSE_RANK() ordered by salary descending also works and extends to the nth salary."),
    ("Numbers", "A list holds the numbers 0 to n with one missing. Find it without extra memory.", "What should they add up to?",
     "expected total: n(n+1)/2|n * (n|sum of|expected|formula|range; subtract the actual total: subtract|minus|difference|- sum|actual; another way with XOR: xor|^|overflow; linear time, no extra memory: o(n)|o(1)|linear|constant",
     "The expected sum of 0 to n is n(n+1)/2. Subtract the actual sum of the list and the difference is the missing number. XOR of all positions and values gives the same answer without overflow. It takes O(n) time and O(1) space."),
    ("Graphs", "Find the fewest steps from one corner of a grid to the other when some cells are blocked.", "What does the first arrival at the goal tell you?",
     "breadth-first search: bfs|breadth; a queue: queue|deque; remember visited cells: visited|seen; stay inside the grid and skip walls: bound|inside|wall|obstacle|block|valid; no path: -1|no path|unreachable|none|impossible",
     "Use breadth-first search. Put the start in a queue with distance 0, take cells out one by one, and add neighbours that are inside the grid, not blocked and not visited. The first time we reach the goal, its distance is the answer. "
     "If the queue empties, there is no path. It takes O(rows x columns) time."),
]
CODING = [{"id": _id("c", text), "type": "coding", "skill": topic, "text": text, "hint": hint, "points": points(spec), "model": model}
          for topic, text, hint, spec, model in _CODING]

TO_ASK = ["What does success look like in this role after 90 days?", "What is the biggest challenge facing the team right now?",
          "How is the work planned and reviewed in a normal week?", "How do you help new people learn the job?",
          "What would you want me to improve first?", "What are the next steps after this interview?"]
