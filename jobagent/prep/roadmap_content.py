"""Learning roadmaps, written for JobPilot.

MODULES are the stages. Several roadmaps share a stage, so a finished topic counts in all of them.
Line 1: id | title | hours (a rough guess for a beginner) | quiz skill or - | official or free place to learn
Other lines: topic: point; point; point"""

_MODULES = """
prog | Programming basics | 40 | Python | https://docs.python.org/3/tutorial/
Values and decisions: variables and types; if and else; loops; reading an error message
Functions: arguments and return values; scope; splitting a problem into steps
Collections: lists; dictionaries; sets; when to use which
Files and errors: reading and writing files; handling exceptions; working with JSON and CSV

python2 | Python for real projects | 30 | Python | https://docs.python.org/3/
Project setup: virtual environments; installing packages; a sensible folder layout
Classes: methods and attributes; inheritance and when to avoid it; dataclasses
Going faster: generators; comprehensions; finding slow code before changing it
Clean code: type hints; logging; naming; small functions

dsa | Data structures and algorithms | 60 | Data Structures | https://www.geeksforgeeks.org/learn-data-structures-and-algorithms-dsa-tutorial/
Counting the cost: time and space; best and worst case; comparing two solutions
Arrays and strings: two pointers; sliding window; prefix sums
Stacks, queues and hash maps: matching brackets; counting; looking things up fast
Trees and graphs: traversal; breadth-first and depth-first search; shortest paths
Sorting, searching and recursion: binary search; merge sort; memoisation

git | Git and teamwork | 10 | Git | https://git-scm.com/book/en/v2
Daily use: commit; branch; merge; undo a mistake
Working with others: pull requests; reviews; resolving conflicts
A public profile: a clear readme; small commits; pinned projects

linux | Linux and the command line | 20 | Linux | https://linuxjourney.com/
Moving around: files and folders; permissions; searching text
Processes and services: listing and stopping processes; systemd; reading logs
Shell scripts: variables; loops; scheduling with cron
Remote work: SSH keys; copying files; basic network checks

sql | SQL and relational databases | 30 | SQL | https://www.postgresql.org/docs/current/tutorial.html
Reading data: select and filter; sorting; joins; grouping
Harder questions: subqueries; common table expressions; window functions
Designing tables: keys; normal forms; constraints
Speed and safety: indexes; reading a query plan; transactions

web | HTML, CSS and the browser | 30 | HTML | https://developer.mozilla.org/en-US/docs/Learn_web_development
Structure: meaningful HTML; forms; links and images
Layout: box model; flexbox; grid; phone screens first
Access for everyone: labels; keyboard use; contrast
How the browser works: requests; loading order; developer tools

js | JavaScript | 40 | JavaScript | https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide
The language: scope and closures; arrays and objects; modules
The page: finding and changing elements; events; forms
Waiting for things: promises; async and await; fetching data; showing errors
TypeScript first steps: types for functions; interfaces; unions

react | React | 35 | React | https://react.dev/learn
Components: props; state; lists and keys
Effects and data: loading data; cleaning up; loading and error states
Structure: custom hooks; context; routing; forms
Quality: testing a component; avoiding needless renders; accessible controls

api | Building APIs | 35 | REST APIs | https://developer.mozilla.org/en-US/docs/Web/HTTP
HTTP: methods; status codes; headers; idempotent requests
Design: naming; validation; paging; error format
Signing in: sessions and tokens; hashing passwords; roles
A finished service: one framework end to end; database access; documentation

backend2 | Backends that survive | 35 | Microservices | https://12factor.net/
Caching and queues: what to cache; expiry; background jobs
Reliability: timeouts; retries; rate limits; safe failures
Seeing what happens: logs; metrics; traces
Growing: more servers; reading from replicas; splitting services only when needed

design | System design | 30 | Microservices | https://github.com/donnemartin/system-design-primer
Asking first: users; load; what matters most
Building blocks: load balancer; cache; queue; storage types
Trade-offs: consistency against availability; cost against speed
Practice designs: link shortener; chat; news feed

test | Testing | 20 | Unit Testing | https://docs.pytest.org/
What to test: normal, edge and error cases; the testing pyramid
Unit tests: arrange, act, assert; fakes and mocks; readable failures
Whole-app tests: browser tests; test data; dealing with flaky tests

manualqa | Manual testing | 25 | Unit Testing | https://www.istqb.org/certifications/certified-tester-foundation-level
Test design: equivalence classes; boundary values; decision tables
Bug reports: steps to repeat; expected and actual; severity and priority
Test plans: scope; risk; regression; exit rules
API checks: requests by hand; status codes; schema checks

autoqa | Test automation | 35 | Test Automation | https://playwright.dev/docs/intro
Browser automation: stable locators; waiting correctly; page objects
Data and setup: fixtures; clean test data; running in parallel
In the pipeline: running on every change; reports; handling flaky tests

docker | Containers | 20 | Docker | https://docs.docker.com/get-started/
Images: Dockerfile; layers; small images
Running: ports; volumes; networks; environment values
Several services: Compose; health checks; start order

k8s | Kubernetes | 35 | Kubernetes | https://kubernetes.io/docs/tutorials/
Core objects: pods; deployments; services
Configuration: config maps; secrets; storage
Running it well: probes; limits; rolling updates; reading events

cloud | Cloud basics | 35 | AWS | https://aws.amazon.com/getting-started/
Access: users and roles; least permission; keys kept out of code
Compute and storage: virtual machines; object storage; managed databases
Network: private and public subnets; firewalls; load balancers
Cost: budgets and alerts; right sizing; switching off what is idle

iac | Infrastructure as code | 25 | CI/CD | https://developer.hashicorp.com/terraform/tutorials
Terraform: providers; state; plan and apply; modules
Pipelines: build; test; deploy; roll back
Secrets: vaults; rotation; never in the repository

observe | Monitoring and incidents | 25 | Linux | https://sre.google/books/
Signals: latency; traffic; errors; saturation
Goals: service levels; error budgets; useful alerts
Incidents: roles; calm updates; review without blame

net | Networking | 25 | Networking | https://www.cloudflare.com/learning/
Layers: IP addresses; TCP and UDP; ports
Names and routes: DNS; subnets; routing; NAT
Safe traffic: TLS; firewalls; VPN
Finding faults: ping; traceroute; packet capture

sec | Security basics | 30 | Cybersecurity | https://owasp.org/www-project-top-ten/
Principles: confidentiality, integrity, availability; least permission; defence in layers
Common attacks: injection; cross-site scripting; phishing; weak passwords
Protection: hashing; encryption; multi-factor sign-in; patching

soc | Security operations | 40 | Cybersecurity | https://attack.mitre.org/
Logs: what to collect; reading Windows and Linux logs; time lines
Detection: SIEM searches; tuning alerts; MITRE ATT&CK
Response: contain; remove; recover; write it up
Practice lab: a small home network; sample attacks; your own rules

pentest | Penetration testing | 50 | Cybersecurity | https://portswigger.net/web-security
Rules first: written permission; scope; safe handling of data
Finding openings: scanning; enumerating; reading versions
Web testing: injection; broken access control; session faults
Reporting: risk in plain words; proof; how to fix it

stats | Statistics | 30 | Statistics | https://www.khanacademy.org/math/statistics-probability
Describing data: averages; spread; outliers; charts that do not mislead
Probability: conditional probability; common distributions
Testing ideas: samples; confidence intervals; p-values; A/B tests

excel | Spreadsheets | 15 | Excel | https://support.microsoft.com/excel
Formulas: lookups; conditions; dates and text
Summaries: pivot tables; charts; named ranges
Clean files: removing duplicates; validation; one table per sheet

bi | Dashboards and BI | 30 | Power BI | https://learn.microsoft.com/power-bi/
Model: facts and dimensions; relationships; dates
Measures: totals; ratios; comparing periods
Design: one question per page; right chart; filters; refresh

analysis | Data analysis | 35 | Data Analysis | https://pandas.pydata.org/docs/getting_started/
Cleaning: missing values; wrong types; joins that multiply rows
Exploring: grouping; trends; segments
Telling it: the answer first; one chart per point; limits of the data

ml | Machine learning | 50 | Machine Learning | https://scikit-learn.org/stable/user_guide.html
Setup: features and labels; train, validation and test; leakage
Models: linear models; trees; boosting; clustering
Judging: precision and recall; cross-validation; baselines
Improving: feature work; tuning; explaining a prediction

dl | Deep learning | 45 | Deep Learning | https://pytorch.org/tutorials/
Networks: layers; loss; backpropagation; optimisers
Training: batches; overfitting; learning rate; using a GPU
Architectures: convolution; attention; transfer learning

llm | Language models and RAG | 40 | LLM | https://huggingface.co/learn
Using models: prompts; structured output; cost and speed
Your own data: chunks; embeddings; retrieval; citing sources
Judging answers: test sets; made-up facts; human review
Agents: tools; limits; approval before risky actions

mlops | Models in production | 35 | Docker | https://mlflow.org/docs/latest/
Repeatable work: data versions; experiment tracking; pipelines
Serving: batch and live predictions; containers; rollback
Watching: drift; data quality; retraining

dataeng | Data pipelines | 45 | ETL | https://airflow.apache.org/docs/
Moving data: batch and streaming; file formats; incremental loads
Scheduling: dependencies; retries; runs that can repeat safely
Warehouse: star schema; partitions; cost of a query
Quality: tests on data; lineage; alerts

cembed | C for microcontrollers | 40 | Embedded Systems | https://en.cppreference.com/w/c
C you need: pointers; structs; bit operations; volatile
Memory: stack and heap; flash and RAM; linker map
Tools: cross compiler; debugger; make

mcu | Microcontrollers and peripherals | 45 | Embedded Systems | https://www.st.com/en/microcontrollers-microprocessors/stm32-32-bit-arm-cortex-mcus.html
Inputs and outputs: registers; pull-ups; debouncing
Time: timers; PWM; interrupts; low-power modes
Buses: UART; I2C; SPI; CAN
Reading a datasheet: limits; timing diagrams; errata

rtos | Real-time systems | 30 | Embedded Systems | https://www.freertos.org/Documentation/00-Overview
Tasks: priorities; scheduling; stack size
Sharing: queues; semaphores; mutexes; priority inversion
Finding faults: watchdog; tracing; measuring jitter

elec | Electronics | 30 | Electronics | https://www.allaboutcircuits.com/textbook/
Circuits: Ohm's law; dividers; filters
Parts: diodes; transistors; op-amps; regulators
Bench work: multimeter; oscilloscope; soldering
Boards: schematic; layout; grounding; design checks

ros | ROS 2 | 40 | Robotics | https://docs.ros.org/en/jazzy/Tutorials.html
Building blocks: nodes; topics; services; actions
Projects: packages; launch files; parameters
Tools: RViz; rosbag; simulation in Gazebo
Frames: coordinate transforms; robot description files

robomath | Robot motion and control | 45 | Robotics | https://modernrobotics.northwestern.edu/
Geometry: rotation matrices; transforms; quaternions
Arms and wheels: forward and inverse kinematics; differential drive
Control: PID; tuning; stability; saturation
Planning: grids and graphs; A*; avoiding obstacles

perception | Robot sensing | 40 | Robotics | https://docs.opencv.org/4.x/d9/df8/tutorial_root.html
Sensors: cameras; lidar; IMU; encoders; noise
Vision: calibration; features; detection
Where am I: Kalman filter; sensor fusion; mapping and localisation

iot | Connected devices | 30 | IoT | https://mqtt.org/getting-started/
Connecting: Wi-Fi; Bluetooth Low Energy; MQTT
Cloud side: device identity; storing readings; dashboards
Safety: secure start; updates over the air; keys on devices

cad | CAD and drawings | 40 | Mechanical | https://ocw.mit.edu/courses/2-007-design-and-manufacturing-i-spring-2009/
Modelling: sketches; features; assemblies
Drawings: views; dimensions; geometric tolerances
Checking: interference; mass; revision control

mech | Mechanical design | 45 | Mechanical | https://ocw.mit.edu/courses/2-007-design-and-manufacturing-i-spring-2009/
Strength: stress and strain; bending; fatigue; safety factor
Machine parts: gears; bearings; shafts; fasteners
Materials and making: choosing materials; machining; casting; sheet metal; 3D printing
Simulation: boundary conditions; mesh; checking against a hand calculation

power | Electrical power | 45 | Electrical | https://ocw.mit.edu/courses/6-061-introduction-to-electric-power-systems-spring-2011/
Circuits: AC and DC; three phase; power factor
Machines: transformers; motors; generators
Protection: earthing; breakers; relays; safe isolation
Drawings and rules: single-line diagrams; cable sizing; local codes

plc | Industrial automation | 35 | Electrical | https://www.plcopen.org/
PLC basics: inputs and outputs; ladder logic; timers and counters
Panels and drives: contactors; variable-speed drives; sensors
Operator screens: HMI; alarms; SCADA
Safety: emergency stops; interlocks; lockout

vlsi | Digital design and VLSI | 50 | Electronics | https://hdlbits.01xz.net/wiki/Main_Page
Logic: gates; flip-flops; state machines
Verilog: modules; blocking and non-blocking; test benches
Timing: set-up and hold; clock domains; pipelines
Flow: synthesis; place and route; verification

civil | Civil and site engineering | 45 | Civil | https://ocw.mit.edu/courses/civil-and-environmental-engineering/
Structures: loads; beams and columns; reinforced concrete
Site work: levelling; foundations; concrete quality
Planning: quantities; schedules; critical path
Safety and quality: site rules; inspections; records

auto | Automotive systems | 40 | Mechanical | https://www.sae.org/standards/
Vehicle: powertrain; brakes; suspension
Electric vehicles: battery packs; motors; charging; thermal control
Electronics: control units; CAN; diagnostics
Safety: failure analysis; functional safety; testing

android | Android apps | 45 | Mobile | https://developer.android.com/courses
Kotlin: null safety; data classes; coroutines
Screens: Compose; navigation; state
Data: local database; network calls; working offline
Release: permissions; testing; signing; the store

ios | iOS apps | 45 | Mobile | https://developer.apple.com/tutorials/swiftui
Swift: optionals; structs; protocols
Screens: SwiftUI; navigation; state
Data: storage; network calls; async code
Release: permissions; testing; signing; the store

java | Java and Spring | 45 | Java | https://dev.java/learn/
Language: classes; collections; exceptions; streams
Spring Boot: controllers; dependency injection; data access
Production: configuration; testing; memory and threads

uxr | User research | 25 | UX Design | https://www.nngroup.com/articles/
Asking: interviews without leading questions; surveys
Watching: usability tests; notes; patterns
Deciding: problem statements; journeys; priorities

uid | Interface design | 40 | UX Design | https://www.w3.org/WAI/tips/designing/
Layout: grids; spacing; type; visual order
Systems: components; states; tokens
Prototypes: flows; feedback; handover to developers
Access for everyone: contrast; focus; touch size

portfolio | Portfolio | 20 | - | https://www.nngroup.com/articles/ux-design-portfolios/
Choose: two or three strong pieces; your own part made clear
Explain: problem; choices; result
Present: a ten-minute walk-through; questions you will get

product | Product management | 40 | Project Management | https://www.svpg.com/articles/
Finding the problem: customer interviews; size of the need; what they do today
Choosing: priorities; saying no; a clear goal number
Shipping: short specs; trade-offs; launch plan
Learning: funnels; retention; experiments

agile | Agile and delivery | 20 | Agile | https://scrumguides.org/
Planning: backlog; estimates; sprint goal
Running: stand-ups; removing blockers; reviews
Risk: dependencies; clear status; saying early that a date will slip

ba | Business analysis | 35 | Agile | https://www.iiba.org/knowledgehub/business-analysis-body-of-knowledge-babok-guide/
Requirements: interviews; user stories; acceptance criteria
Process: flow diagrams; gaps; what happens when it fails
Agreement: stakeholders; sign-off; handling changes

seo | Search and content | 30 | SEO | https://developers.google.com/search/docs
Search basics: crawling; indexing; what people search for
On the page: titles; structure; internal links; speed
Content: useful first; updating; measuring

ads | Paid marketing | 30 | PPC | https://skillshop.withgoogle.com/
Accounts: campaigns; keywords; match types
Money: bids; budgets; cost per result
Improving: negative keywords; testing ads; landing pages
Reports: conversions; attribution; what to stop

sales | Sales | 30 | Sales | https://academy.hubspot.com/
Finding: ideal customer; research; first message
Talking: open questions; listening; next step
Closing: objections; proposal; agreeing on dates
Keeping track: pipeline; forecast; notes

support | Customer success | 25 | Customer Support | https://academy.hubspot.com/
Helping: understanding the real problem; calm replies; clear steps
Tools: tickets; priorities; help articles
Keeping customers: onboarding; health signs; renewals

hr | Hiring and HR | 30 | HR | https://www.shrm.org/topics-tools
Hiring: job descriptions; search strings; fair interviews
Employee life: onboarding; feedback; leaving
Rules: contracts; leave; privacy; local labour law

fin | Finance and accounting | 45 | Accounting | https://www.khanacademy.org/economics-finance-domain
Statements: income; balance sheet; cash flow; how they connect
Analysis: ratios; trends; comparing companies
Models: forecasts; scenarios; discounted cash flow
Books: double entry; month end; reconciliation

ops | Operations and supply chain | 35 | Excel | https://www.ascm.org/learning-development/
Demand: forecasts; safety stock; reorder points
Flow: suppliers; lead times; warehouses; transport
Improving: bottlenecks; waste; root causes
Numbers: service level; cost to serve; stock turns

write | Technical writing | 30 | - | https://developers.google.com/tech-writing
Clear sentences: short; active; one idea each
Kinds of page: tutorial; how-to; reference; explanation
Tools: Markdown; screenshots; docs next to code
Checking: follow your own steps; reader feedback

customer | Talking with customers | 25 | Sales | https://academy.hubspot.com/
Discovery: goals; limits; who decides
Demo: their problem, not every feature; what to do when it breaks
Proof: trial with a clear goal; security questions; handover

hired | Get hired | 25 | - | https://www.careeronestop.org/JobSearch/job-search.aspx
Proof of work: one finished project for this role; a clear readme or summary; a result you can explain
Resume: tailored to the job; results with true numbers; one page if you are early in your career
Interviews: five true stories; questions for them; two spoken practice interviews
Applying: a list of target companies; follow-ups; learning from each no
"""

# id | title | field | one line | stages
_ROADMAPS = """
software-engineer | Software Engineer | Software | Solid basics that work in any language or company. | prog dsa git sql api test design hired
python-developer | Python Developer | Software | From first script to a deployed service. | prog python2 git sql api test docker hired
frontend-developer | Frontend Developer | Software | Fast, clear screens that everyone can use. | web js git react test hired
backend-developer | Backend Developer | Software | APIs, data and services that stay up. | prog git sql api backend2 docker design hired
full-stack-developer | Full Stack Developer | Software | One whole product, from screen to database. | web js react git sql api docker hired
java-developer | Java Developer | Software | Java and Spring for product and service companies. | prog java dsa sql api test design hired
android-developer | Android Developer | Software | Apps from first screen to the store. | prog git android api test hired
ios-developer | iOS Developer | Software | Swift apps from first screen to the store. | prog git ios api test hired
qa-engineer | QA Engineer | Software | Find problems before customers do. | manualqa sql prog git autoqa hired
data-analyst | Data Analyst | Data and AI | Turn raw numbers into a decision. | excel sql stats analysis bi hired
data-scientist | Data Scientist | Data and AI | Statistics, models and clear explanations. | prog sql stats analysis ml dl hired
data-engineer | Data Engineer | Data and AI | Reliable data that others can build on. | prog sql linux dataeng docker cloud hired
machine-learning-engineer | Machine Learning Engineer | Data and AI | Models that work outside the notebook. | prog stats ml dl docker mlops hired
ai-engineer | AI Engineer | Data and AI | Useful products on top of language models. | prog python2 api llm docker mlops hired
bi-developer | BI Developer | Data and AI | Dashboards that people open every morning. | excel sql bi dataeng analysis hired
devops-engineer | DevOps Engineer | Cloud and security | Ship often, safely. | linux git net docker iac cloud k8s observe hired
cloud-engineer | Cloud Engineer | Cloud and security | Build and run systems in the cloud. | linux net cloud iac docker observe hired
site-reliability-engineer | Site Reliability Engineer | Cloud and security | Keep services healthy under real load. | linux net prog docker k8s observe design hired
security-analyst | Cybersecurity Analyst | Cloud and security | Spot attacks early and respond calmly. | net linux sec soc prog hired
penetration-tester | Penetration Tester | Cloud and security | Find weaknesses, with permission, and explain them. | net linux sec prog pentest hired
robotics-engineer | Robotics Engineer | Robotics and hardware | Sense, plan and move in the real world. | prog linux ros robomath perception git hired
robotics-software-engineer | Robotics Software Engineer | Robotics and hardware | Dependable software for machines that move. | prog python2 linux ros perception test docker hired
mechatronics-engineer | Mechatronics Engineer | Robotics and hardware | Mechanics, electronics and code in one machine. | elec cembed mcu cad robomath plc hired
embedded-engineer | Embedded Systems Engineer | Robotics and hardware | Code that runs next to the hardware. | elec cembed mcu rtos git test hired
iot-engineer | IoT Engineer | Robotics and hardware | Devices that report home safely. | prog elec mcu iot cloud sec hired
automation-engineer | Automation Engineer | Robotics and hardware | Control machines and production lines. | elec power plc net prog hired
vlsi-engineer | VLSI Engineer | Robotics and hardware | From logic to working silicon. | elec vlsi linux prog hired
mechanical-design-engineer | Mechanical Design Engineer | Core engineering | Parts that fit, last and can be made. | cad mech prog hired
electrical-engineer | Electrical Engineer | Core engineering | Power, machines and protection. | elec power plc hired
civil-engineer | Civil Engineer | Core engineering | Safe structures, on time. | cad civil excel agile hired
automotive-engineer | Automotive Engineer | Core engineering | Vehicles, and the electronics that run them. | cad mech auto elec hired
product-manager | Product Manager | Product and design | Choose the right problem and get it solved. | product uxr analysis agile hired
business-analyst | Business Analyst | Product and design | Between the people who ask and the people who build. | ba excel sql agile bi hired
project-manager | Project Manager | Product and design | Work that finishes, with no surprises. | agile excel ba customer hired
ui-ux-designer | UI/UX Designer | Product and design | Understand people, then design for them. | uxr uid web portfolio hired
technical-writer | Technical Writer | Product and design | Explain hard things simply. | write git web portfolio hired
digital-marketer | Digital Marketer | Business | Reach the right people and prove it worked. | seo ads analysis excel hired
sales-executive | Sales Executive | Business | Understand a need and close honestly. | sales customer excel hired
customer-success-manager | Customer Success Manager | Business | Help customers get what they paid for. | support customer excel analysis hired
hr-recruiter | HR and Recruiter | Business | Hire fairly and look after people. | hr excel customer hired
financial-analyst | Financial Analyst | Business | What the numbers say about what to do next. | fin excel sql analysis hired
operations-manager | Operations and Supply Chain | Business | The right thing in the right place at the right time. | ops excel analysis agile hired
solutions-engineer | Solutions Engineer | Business | Explain technology to customers and make it fit. | api cloud sql customer hired
"""

# Other words people use for the same role.
ALIASES = {
    "software-engineer": ["sde", "software developer", "programmer"], "frontend-developer": ["front end engineer", "react developer", "web developer"],
    "backend-developer": ["back end engineer", "node developer", "django developer", "api developer"], "qa-engineer": ["test engineer", "sdet", "quality analyst", "tester"],
    "ai-engineer": ["generative ai engineer", "llm engineer", "applied ai engineer"], "machine-learning-engineer": ["ml engineer", "deep learning engineer", "computer vision engineer"],
    "site-reliability-engineer": ["sre", "platform engineer"], "security-analyst": ["soc analyst", "security engineer", "information security"],
    "robotics-engineer": ["robot engineer", "autonomy engineer", "motion planning"], "robotics-software-engineer": ["ros developer"],
    "embedded-engineer": ["firmware engineer", "embedded software"], "automation-engineer": ["plc", "controls engineer", "instrumentation"],
    "vlsi-engineer": ["asic", "fpga", "rtl design", "hardware design"], "mechanical-design-engineer": ["mechanical engineer", "design engineer", "manufacturing engineer"],
    "civil-engineer": ["site engineer", "structural engineer"], "project-manager": ["program manager", "scrum master"], "ui-ux-designer": ["product designer", "ux", "interaction designer"],
    "digital-marketer": ["marketing", "seo", "ppc", "growth"], "sales-executive": ["account executive", "business development", "account manager"],
    "customer-success-manager": ["customer support", "support specialist", "customer service"], "hr-recruiter": ["human resources", "talent acquisition", "people partner"],
    "financial-analyst": ["accountant", "finance"], "operations-manager": ["supply chain", "logistics", "operations analyst"],
    "solutions-engineer": ["sales engineer", "presales", "implementation consultant"], "data-scientist": ["applied scientist", "research scientist"],
    "bi-developer": ["power bi", "business intelligence", "tableau"], "devops-engineer": ["release engineer", "infrastructure engineer"],
}


def _slug(text: str) -> str:
    return "".join(c if c.isalnum() else "-" for c in text.lower()).strip("-").replace("--", "-")


def _parse():
    modules = {}
    for block in _MODULES.strip().split("\n\n"):
        head, *rows = block.splitlines()
        mid, title, hours, quiz, link = [x.strip() for x in head.split("|")]
        topics = []
        for row in rows:
            name, points = row.split(": ", 1)
            topics.append({"id": f"{mid}.{_slug(name)}"[:60], "title": name, "points": [p.strip() for p in points.split(";")]})
        modules[mid] = {"id": mid, "title": title, "hours": int(hours), "quiz": None if quiz == "-" else quiz, "link": link, "topics": topics}
    maps = {}
    for row in _ROADMAPS.strip().splitlines():
        rid, title, field, line, stages = [x.strip() for x in row.split("|")]
        maps[rid] = {"id": rid, "title": title, "field": field, "summary": line, "stages": stages.split()}
    return modules, maps


MODULES, ROADMAPS = _parse()
TOPICS = {t["id"] for m in MODULES.values() for t in m["topics"]}
