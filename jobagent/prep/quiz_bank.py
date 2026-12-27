"""Multiple-choice questions by skill, written for JobPilot. Data only; practice.py picks and marks them.

question | right answer | wrong | wrong | wrong | why      (options are shuffled when a round starts)"""
from __future__ import annotations

import hashlib

_TECH = """
# Python
What does [1, 2] + [3] give? | [1, 2, 3] | [4, 5] | [[1, 2], 3] | An error | Adding lists joins them into a new list.
Which of these can be a dictionary key? | A tuple of strings | A list | A set | Another dictionary | Keys must be hashable. Lists, sets and dictionaries can change, so they are not.
Why is def f(items=[]) risky? | The same list is reused between calls | It runs slowly | Lists can't be defaults | Python refuses a list as a default and raises an error | The default is created once, when the function is defined, so changes to it stay.
What does a generator save compared with a list? | Memory | Typing | Disk space | Error handling | It produces one value at a time and never holds them all.
What does "with open(path) as f" guarantee? | The file is closed, even after an error | The file exists | The file is read faster | The file is locked so other programs can't open it | The context manager closes the file when the block ends for any reason.
# Data Structures
How long does a lookup in a hash table take on average? | O(1) | O(log n) | O(n) | O(n log n) | The key's hash points almost directly at its place.
What must be true before binary search works? | The data is sorted | The data has no repeats | The data holds numbers | The length is even | Each step throws away half, which is only safe when the order is known.
Which structure serves items in the order they arrived? | Queue | Stack | Heap | Set | A queue is first in, first out.
Which method finds the shortest path by number of steps in an unweighted graph? | Breadth-first search | Depth-first search | Binary search | Quick sort | It visits everything one step away, then two steps away, and so on.
What is the worst case of quick sort with poor pivots? | O(n^2) | O(n log n) | O(n) | O(log n) | If each pivot splits off one element, there are n rounds of up to n work.
# Git
What does git commit save? | The staged changes, in your local history | All files, on the server | Only new files | Your open editor tabs | Nothing reaches the server until you push.
Which command undoes a pushed commit safely? | git revert | git reset --hard | git clean | git stash | Revert adds a new commit that cancels the old one, so shared history stays intact.
What causes a merge conflict? | Both branches changed the same lines | Two branches share a name | A commit has no message | One branch has more commits than the other one | Git can't know which version you want.
What is a pull request for? | Reviewing changes before they are merged | Downloading a repository | Deleting a branch | Copying the newest commits onto your own computer | Teammates can read, comment and test first.
A secret was pushed to a public repository. What comes first? | Replace the secret with a new one | Delete the file in a new commit | Rename the repository | Wait to see if anyone notices | It stays in the history and may already be copied, so it must stop working.
# Linux
What does chmod 640 file allow? | Owner reads and writes, group reads | Everyone reads | Group reads and writes | Owner reads, writes and runs; everyone else reads | 6 is read and write, 4 is read, 0 is nothing.
Which command follows a log as it grows? | tail -f app.log | cat app.log | head app.log | sort app.log | -f keeps printing new lines.
What does an exit code of 0 mean? | The command succeeded | The command failed | The command is still running | The command was not found | Any other number signals a problem.
Which signal asks a process to stop but lets it clean up? | SIGTERM | SIGKILL | SIGSTOP | SIGCONT | SIGKILL can't be handled, so the process gets no chance to finish.
A disk is full. Which command shows what each folder uses? | du -sh * | ps aux | chmod -R | uname -a | du adds up the size of files; df shows free space per disk.
# SQL
Which join keeps every row of the first table? | LEFT JOIN | INNER JOIN | CROSS JOIN | SELF JOIN | Rows without a match get NULL in the other table's columns.
How do you filter on a total after GROUP BY? | HAVING | WHERE | ORDER BY | LIMIT | WHERE runs before grouping, HAVING after it.
What does "NULL = NULL" return? | NULL | True | False | An error | NULL means unknown, so use IS NULL.
What is the usual cost of adding an index? | Slower writes and more storage | Slower reads | Lost rows | Every query must then name the index it wants to use | Each insert or update must also change the index.
How do you stop SQL injection? | Pass values as parameters | Hide error messages | Use longer table names | Encrypt the table | The database then never reads a value as part of the command.
# HTML
Which element should start a form submission? | button | div | span | p | A real button works with the keyboard and screen readers.
What does the alt text of an image do? | Describes it for people who can't see it | Sets its size | Makes it load faster | Gives search engines a link to the full-size picture | It is also shown when the image fails to load.
In CSS, which selector is the most specific? | #menu | .menu | nav | * | An id beats a class, and a class beats an element.
Which layout tool suits rows and columns together? | CSS grid | Float | Inline-block | Position: fixed | Flexbox handles one direction at a time.
Which rule changes the layout on small screens? | @media (max-width: 600px) | @import | @font-face | @supports (display: small-screen) | Media queries apply styles when a condition is true.
# JavaScript
What is the difference between == and ===? | === also compares the type | === is faster to type | == compares references only | There is none | "5" == 5 is true, "5" === 5 is false.
What does an async function return? | A promise | An array | A callback | Undefined, always | Use await or then to get the value.
What is a closure? | A function that remembers variables from where it was made | A finished promise | A sealed object | A function that runs once and then deletes its variables | The variables stay alive as long as the function does.
Which call makes a new array and leaves the old one alone? | items.map(fn) | items.push(x) | items.sort() | items.splice(0, 1) | The others change the array in place.
Does fetch() reject when the server answers 404? | No, check response.ok | Yes, always | Only with await | Yes, for every status that is not 200 | It rejects only when no answer arrives, for example with no network.
# React
What happens when state is set? | The component renders again | The page reloads | The file is recompiled | The whole page is rebuilt and all inputs lose their text | React compares the result and updates only what changed.
Why do list items need a key? | So React can tell items apart between renders | To sort them | To style them | So React can sort the items in the order of their keys | Without stable keys, state can end up on the wrong item.
When does useEffect(fn, []) run fn? | After the first render | Before every render | On every click | Never | The empty list means nothing it depends on can change.
How should state that is an array be changed? | Set a new array | Push into the old one | Edit it with an index | Use a global variable | React compares references, so changing the old array may show nothing.
Two sibling components need the same value. Where does it go? | In their closest shared parent | In both | In the address bar | In a copy of the value kept by each of the two components | The parent holds it and passes it down.
# REST APIs
Which status fits "you are signed in but not allowed"? | 403 | 401 | 404 | 500 | 401 means the server doesn't know who you are.
Which method should be safe to repeat with the same result? | PUT | POST | None of them | Only CONNECT | PUT sets a full value, so doing it twice changes nothing more.
Why page a long list? | To keep answers small and fast | To hide data | To avoid HTTPS | So that the database does not need an index | Unlimited answers grow until they fail.
Which status fits a request with a missing field? | 400 or 422 | 200 | 301 | 500, because the server could not finish | The caller has to fix the request.
Where should an API key for a paid service live? | On the server, outside the code | In the page's JavaScript | In the web address | In the page, but with its letters mixed up first | Anything sent to a browser can be read by its user.
# Microservices
What does a cache trade away for speed? | Freshness | Security | Readability | Colour | The copy may be out of date until it expires.
Why set a timeout on a call to another service? | So a slow service can't hold up yours | To save disk space | To make it answer faster | So the other service knows how fast it has to answer | Without one, waiting requests pile up until nothing works.
What does a message queue give you? | Work can wait and be retried | Faster typing | Fewer servers, always | Every message is handled at the moment it is sent | The sender doesn't need the receiver to be ready.
Why should a payment request carry an idempotency key? | A retry then can't charge twice | It hides the amount | It makes it cheaper | It lets the server skip checking the card details | The server recognises the repeat and returns the first result.
What is a good first design for a new small product? | One well-organised application | Forty services | A service per table | One service for each table, so data is never shared | Splitting adds network faults and running costs you may never need.
# Unit Testing
What should a unit test check? | Behaviour that matters to callers | Every private variable | The colour of the output | Every private helper and variable inside the class | Tests tied to internals break when nothing is wrong.
You test an age limit of 18. Which values matter most? | 17, 18 and 19 | 5, 50 and 80 | Only 18 | Any random ones | Mistakes gather at the edges.
Why replace a payment service with a fake in tests? | Tests stay fast and charge no one | The real one is wrong | Fakes find more bugs | Fakes find mistakes the real service would hide | Keep one separate test for the real connection.
A bug is reported. What is a good first step? | Write a test that shows it | Rewrite the module | Remove the feature | Add a try and except around the failing line | The test proves the fix and stops the bug coming back.
What does 100% line coverage prove? | Each line ran at least once | There are no bugs | Every case was checked | Every possible input has been checked at least once | A line can run without its result being checked.
# Test Automation
Which way of finding a button lasts longest? | By its role and name | By its position on screen | By a generated class | By a long XPath | Users see the name, and layout changes don't touch it.
A test fails one time in ten. What should you do? | Find the cause of the timing problem | Run it until it passes | Delete the suite | Raise the number of retries until it always passes | A test people don't trust is ignored when it is right.
What should each test do about data? | Create what it needs | Use what the last test left | Use real customers | Share one account | Then tests can run alone, in any order and together.
Which tests should there be the fewest of? | Whole-app browser tests | Unit tests | Tests of pure functions | Type checks | They are slow and break for many reasons.
What does a page object do? | Keeps a page's locators and actions in one place | Draws the page | Speeds up the browser | Records the user's clicks and replays them later | A changed page then needs one edit.
# Docker
How does an image differ from a container? | A container is a running copy of an image | They are the same | An image is a running container | An image is running and a container is its saved file | One image can start many containers.
Why copy the requirements file before the code? | The install layer can be reused | It is required | It hides the code | Docker refuses to build when the code comes first | Layers are cached until something they depend on changes.
Where should a database container keep its data? | In a volume | In the image | In an environment variable | In the Dockerfile | A container's own files are lost when it is removed.
What does -p 8080:80 do? | Sends port 8080 of the host to port 80 inside | Opens 8080 containers | Limits memory | Opens port 8080 inside the container and port 80 on the host | The host's port comes first.
How do you pass a database password to a container? | At start, from a secret or environment value | In the Dockerfile | In the image name | In the Dockerfile, as long as the image is small | Anything built into an image can be read by whoever has it.
# Kubernetes
What does a Deployment do? | Keeps the wanted number of pods running | Stores passwords | Draws graphs | Gives each pod a public web address of its own | It also replaces pods step by step during an update.
What does a Service give a set of pods? | One steady address | More memory | A login page | Backups | Pods come and go, and their addresses change.
What happens when a readiness probe fails? | The pod gets no traffic | The node restarts | The image is deleted | The cluster stops | A failing liveness probe is what restarts a container.
What happens to a container that passes its memory limit? | It is stopped and restarted | It gets more memory | It is moved to another cluster | Nothing | The reason shown is OOMKilled.
A pod shows CrashLoopBackOff. Where do you look first? | Its logs and events | The DNS provider | The billing page | The other cluster | The program starts and exits again and again, and usually says why.
# AWS
What should an application on EC2 use to reach S3? | An IAM role | A key in the code | The root account | A public bucket | A role gives short-lived access with nothing to leak.
What does S3 store? | Objects such as files | Running programs | Network routes | Temporary files that vanish when a server stops | Each object has a key inside a bucket.
Why put a database in a private subnet? | The internet can't reach it directly | It is cheaper | It is faster | Databases can't be started in a public subnet | Only your own servers need access to it.
How do you survive the loss of one data centre? | Run in two or more availability zones | Use a bigger server | Take weekly backups only | Take a snapshot every week in the same zone | Zones fail separately from each other.
What should you set up on a new account first? | A budget alert and MFA for root | Forty servers | A public bucket | A larger server, so the first visitors are not slowed | Both prevent the most expensive surprises.
# CI/CD
What should run on every change? | Automatic tests | A manual release | A full rewrite | A new server room | Problems are cheapest to fix right after they are made.
What does "terraform plan" do? | Shows what would change | Changes everything now | Deletes the state | Writes documentation | Review the plan before you apply it.
What is a rolling update? | Replacing servers a few at a time | Updating once a year | Turning everything off first | Stopping all servers, updating them and starting again | Users keep being served by the ones not yet replaced.
Why should the same build go to test and then to production? | You release what you tested | It saves a password | It avoids backups | The second build would always take longer | A new build could contain something different.
A release raises errors. What is the best first move? | Roll back | Debug in production for hours | Blame the last commit | Turn off alerts | Stop the harm first, then look for the cause.
# Networking
What does DNS do? | Turns names into addresses | Encrypts traffic | Assigns passwords | Blocks viruses | Browsers need an IP address before they can connect.
How do TCP and UDP differ? | TCP confirms delivery and order | UDP is always encrypted | TCP has no ports | UDP delivers in order and TCP sends without checking | UDP is lighter, which suits calls and games.
How many usable addresses does a /24 network have? | 254 | 24 | 256 | 512 | Of the 256, one names the network and one is for broadcast.
Which port does HTTPS normally use? | 443 | 80 | 22 | 25 | 80 is plain HTTP and 22 is SSH.
You can ping an address but not its name. What is likely wrong? | DNS | The cable | The keyboard | The power supply | The path works, so the lookup of the name is failing.
# Cybersecurity
How should passwords be stored? | As slow, salted hashes | In plain text | In base64 | With a reversible cipher | If the database leaks, each guess is then expensive.
What is phishing? | Tricking someone into giving access | Scanning ports | Guessing by brute force | Trying many passwords until one of them works | It targets people, so filters alone don't stop it.
What does least privilege mean? | Give only the access a task needs | Give admins to everyone | Use short passwords | Give new staff full access and reduce it after a year | A stolen account can then do less harm.
How do you stop stored cross-site scripting? | Escape user content when showing it | Use longer cookies | Hide the menu | Accept only posts from people who are signed in | The browser then shows the text and doesn't run it.
Malware is found on one laptop. What comes first? | Take it off the network | Send it to the user | Post about it | Restart it and check whether the warning comes back | Contain first, then investigate and clean.
# Statistics
Which average is least moved by one huge value? | Median | Mean | Sum | Range | The middle value stays almost the same.
What does a p-value of 0.03 say? | Such a result would be rare if there were no effect | The effect is 3% | There is a 97% chance you are right | There is a 97% chance that the effect is real and useful | It says nothing about how large or useful the effect is.
Ice cream sales and drownings rise together. Why? | Hot weather drives both | Ice cream causes drowning | Drowning sells ice cream | It must be an error | A third factor can move two things at once.
What happens to a confidence interval with more data? | It gets narrower | It gets wider | It moves to zero | Nothing | More data means less uncertainty.
Why should an A/B test not be stopped at the first good day? | Early results swing by chance | It costs more | It is illegal | The result is only valid when both groups are equal in size | Checking often and stopping early finds effects that aren't there.
# Excel
Which function finds a value in another table by a key? | XLOOKUP | SUM | TRIM | TODAY | Older files use VLOOKUP or INDEX with MATCH.
What does $A$1 mean in a formula? | The reference stays when copied | The cell holds money | The cell is locked with a password | The cell is hidden | Without the $ signs the reference moves with the formula.
What is a pivot table for? | Summarising rows by group | Drawing shapes | Checking spelling | Showing one cell's formula in a separate window | You can total, count and compare without formulas.
Which function adds only rows that meet a condition? | SUMIF | COUNT | LEFT | ROUND | SUMIFS takes several conditions.
Numbers don't add up because they are stored as text. What fixes them? | VALUE or Text to Columns | Bold type | Merging cells | A new sheet name | Text is ignored by SUM.
# Power BI
What is a star schema? | One fact table linked to dimension tables | A chart shape | Twelve linked reports | A single wide table that holds every column you have | It keeps filters simple and measures fast.
When is a measure calculated? | When the visual is shown, with its filters | Once, at refresh | Never | Once at each refresh, and then stored in the table | A calculated column is what is stored at refresh.
What does CALCULATE do? | Changes the filters for an expression | Opens a calculator | Sorts a table | Runs a refresh of all tables in the report | It is how you compare, for example, one region with the total.
Why have a separate date table? | For correct comparisons over time | For decoration | To store times only | Because charts can't read dates from other tables | Time functions expect every day to be present once.
How do you show each manager only their own region? | Row-level security | Smaller fonts | Hidden pages | Separate colours | Hiding a page doesn't protect the data behind it.
# Data Analysis
A join doubles your total sales. What is likely? | The key is repeated in one table | Sales doubled | The file is corrupt | The two tables use different names for the key | Each repeat creates another copy of the row.
A column has 30% missing values. What comes first? | Find out why they are missing | Fill in zero | Delete the table | Replace every gap with the average of the column | Missing may mean "no", "unknown" or a broken form.
Which chart shows a trend over time best? | Line | Pie | Radar | 3D bar | The eye follows the slope.
Where should the main finding go in a report? | At the top | On the last page | In a footnote | In the file name | Many readers stop after the first lines.
What does df.groupby("city")["sales"].sum() return? | Total sales per city | One grand total | The sorted table | The number of cities | It splits by city, then adds within each group.
# Machine Learning
Training accuracy is 99% and test accuracy 70%. What is this? | Overfitting | Underfitting | Data entry | Normal and fine | The model learned details of the training rows that don't repeat.
What is data leakage? | The model sees information it won't have in real use | A stolen file | A full disk | Rows are lost when the data is split into parts | Scores then look great and fail in practice.
Only 1% of payments are fraud. Which measure misleads? | Accuracy | Recall | Precision | The confusion matrix | Saying "never fraud" is already 99% accurate.
What does recall measure? | How many real cases were found | How many alarms were right | How fast training was | How many of the raised alarms turned out to be right | Precision is the share of alarms that were right.
What should you try before a complex model? | A simple baseline | A bigger computer | A second dataset | A new language | It tells you whether the complexity earns anything.
# Deep Learning
What does backpropagation compute? | How each weight affects the loss | The size of the dataset | The next batch | The number of layers that the network should have | The optimiser uses those gradients to change the weights.
The loss jumps around and grows. What do you try first? | A lower learning rate | More epochs | A larger learning rate | Fewer labels | Steps that are too large overshoot.
What does dropout do? | Switches off random units in training | Deletes bad data | Lowers the picture size | Removes the rows with the largest errors from the data | The network can't lean on a few units, which reduces overfitting.
What is transfer learning? | Starting from a model trained on other data | Copying files between computers | Moving to a new framework | Training the same model again with a new random start | It needs far less data of your own.
What does attention let a model do? | Weigh which parts of the input matter | Run without data | Skip training | Read the input strictly one word after another | Each position can look at all the others.
# LLM
What does retrieval add to a language model? | Relevant text from your own sources | More layers | A faster keyboard | Extra training on your documents during the night | The answer can then be based on, and cite, those texts.
A model states a false fact confidently. What is this called? | Hallucination | Overclocking | Compression | Tokenising | It produces likely text, which isn't always true text.
What does a higher temperature do? | Makes answers more varied | Heats the computer | Makes answers more correct | Shortens the prompt | Use a low one for facts and formats.
A web page tells your assistant to send out private data. What is this? | Prompt injection | Fine-tuning | Caching | Quantisation | Treat text you fetch as data, never as instructions.
How do you know a prompt change helped? | Test it on a fixed set of examples | Try it once | Ask the model | Ask the model to rate its own new answer | One good answer can be luck.
# ETL
What does idempotent mean for a daily load? | Running it twice gives the same result | It runs twice a day | It never fails | It finishes within the same time every day | You can then retry safely after a failure.
Why load only changed rows? | It is faster and cheaper | It is more colourful | It removes the need for keys | It avoids backups | Full loads grow with the whole history.
Which format suits large analytical tables? | Parquet | A Word file | JSON with indents | A PNG | It stores columns together, so a query reads only what it needs.
A source adds a column and the job breaks. What helps most? | A schema check with a clear alert | A longer night | A new password | Reading every column as text and going on silently | You find out at once, before wrong data spreads.
What does partitioning by date do? | Queries read only the days they need | Encrypts dates | Deletes old rows | Every query has to read all the days in order | Less data is scanned, so it costs less.
# Embedded Systems
Why mark a variable shared with an interrupt as volatile? | The compiler must read it every time | It uses less memory | It becomes faster | The variable is kept when the power goes off | Otherwise a kept copy could hide the change.
What belongs in an interrupt routine? | Short work, such as setting a flag | Long calculations | Printing a report | Waiting for a button | Everything else waits while it runs.
Which bus uses two wires with addresses? | I2C | SPI | UART | PWM | SPI needs a select line per device.
What does a watchdog do? | Restarts the system if the program hangs | Watches the temperature | Encrypts memory | Slows the clock down when the chip gets too warm | The program must reset it regularly to show it is alive.
A button registers three presses at once. What is missing? | Debouncing | More memory | A faster clock | A longer cable | Contacts bounce for a few milliseconds.
# Electronics
What does Ohm's law say? | V = I x R | V = I / R | V = I + R | V = R / I | Two of the values give you the third.
Two 100 ohm resistors are in parallel. What is the total? | 50 ohm | 200 ohm | 100 ohm | 25 ohm | Equal resistors in parallel halve.
What does a capacitor near a chip's supply pin do? | Smooths short dips in the supply | Raises the voltage | Adds colour | Blocks the current when the chip is switched off | It delivers current faster than the distant supply can.
What does a flip-flop hold? | One bit | One byte | One volt | One instruction | It keeps the value until the next clock edge.
What does set-up time mean? | Data must be steady before the clock edge | Time to solder | Time to switch on | How long the data must stay after the clock edge | If data changes too late, the stored value can't be trusted.
# Robotics
What does forward kinematics give you? | The hand's position from the joint angles | The joint angles from a position | The battery level | The joint angles needed to reach a given position | Inverse kinematics goes the other way.
In ROS, what suits a steady stream of sensor data? | A topic | A service | A parameter | A launch file | Any number of nodes can listen to it.
What does the I part of a PID controller fix? | A small error that remains | Noise | A broken sensor | The overshoot after a sudden change of target | It adds up the error over time until it is gone.
Why combine wheel encoders with an IMU? | Each covers the other's weakness | It looks better | One needs no power | The IMU gives the exact position once it has started | Wheels slip and an IMU drifts.
What does a robot need before it can localise with a map? | Sensor readings to compare with the map | A faster arm | A louder motor | A second robot that already knows where it is | It finds the position where readings and map agree.
# IoT
Why does MQTT suit small devices? | Messages are small and connections stay open | It needs no network | It is a programming language | It sends large files faster than a web request can | A broker passes messages on to whoever subscribed.
What is the biggest saving for a battery sensor? | Sleeping between readings | A brighter light | A longer cable | Sending every reading at once over Wi-Fi | The radio and processor use the most power.
How should each device prove who it is? | With its own key or certificate | With one shared password | With its colour | With one strong password that all devices share | One stolen shared password opens every device.
What must an over-the-air update check? | That the file is signed by you | That it is large | The weather | Send the same reading again until someone answers | Otherwise anyone could install their own software.
The network drops for an hour. What should a sensor do? | Store readings and send them later | Delete them | Restart for ever | That the new version has a higher number than the old | A small buffer covers most gaps.
# Mechanical
What is stress? | Force divided by area | Force times length | Mass times speed | Change in length | The same load on a thinner part gives a higher stress.
Why do parts fail far below their strength after many cycles? | Fatigue | Magnetism | Friction only | Paint | Small cracks grow with every load.
What does a safety factor of 2 mean? | It can carry twice the expected load | It lasts two years | It has two parts | It fails as soon as the load is doubled once | It covers unknowns in load, material and making.
Which process suits one custom metal part? | CNC machining | Die casting | Injection moulding | Stamping | The others need an expensive tool that pays off only in large numbers.
What does a tolerance on a drawing give? | The allowed variation of a size | The colour | The price | The exact size that every part must have | Tighter tolerances cost more, so use them only where needed.
# Electrical
What must you do before working on a circuit? | Isolate, lock and test that it is dead | Wear a tie | Work quickly | Switch off the breaker and begin straight away | Testing matters, because the wrong breaker may be off.
What does a transformer change? | AC voltage | DC voltage | Frequency | Power into heat, on purpose | It needs a changing magnetic field, so steady DC doesn't work.
Why correct a low power factor? | To draw less current for the same work | To raise the frequency | To make motors quiet | To raise the voltage that the motor receives | Less current means smaller losses.
In ladder logic, what do two contacts in series mean? | Both must be true | Either may be true | Neither is true | A delay | In parallel, one is enough.
How should an emergency stop fail? | Into the safe, stopped state | Into running | Silently | Into the last speed that was set by the operator | A broken wire must stop the machine as well.
# Civil
Why is steel put in concrete beams? | Concrete is weak in tension | To make it lighter | To speed up drying | Steel stops the water in the concrete from drying | The steel takes the pull on the lower side.
What does a higher water-cement ratio do? | Lowers the strength | Raises the strength | Stops cracks | Changes nothing | Extra water leaves pores when it dries.
What is the critical path? | The tasks that set the finish date | The most expensive tasks | The site road | The tasks that need the largest number of people | A delay on it delays the whole project.
What does a slump test check? | How workable fresh concrete is | The final strength | The steel grade | How strong the concrete will be after 28 days | Strength is tested later, on cubes or cylinders.
What are live loads? | Loads that change, such as people | The weight of the structure | Wind only | Loads during design | The structure's own weight is the dead load.
# Mobile
Where should slow network work run? | Off the main thread | On the main thread | In the layout file | In the icon | A blocked main thread freezes the screen.
When should an app ask for the camera? | When the user needs it, with a reason | At first launch, with everything else | Never | After an update only | People agree more often when they see why.
What should happen with no connection? | Show saved data and say it is offline | Show a blank page | Close the app | Keep loading until the connection comes back | Phones lose signal all the time.
Where do access tokens belong on a phone? | In the system's secure storage | In a text file | In the app's name | In a log | Plain files can be read from a backup or a rooted phone.
What does Kotlin's String? type mean? | The value may be null | The text is long | The text is private | It is a question | The compiler makes you handle the empty case.
# Java
What must you override together with equals()? | hashCode() | toString() | clone() | finalize() | Otherwise equal objects get lost in a HashMap.
What does the final keyword do to a variable? | It can be assigned once | It is deleted | It becomes public | The object it points to can never change | The object it points to can still change.
What does Spring's dependency injection give you? | Parts that can be swapped, for example in tests | A faster disk | Fewer classes | Objects that are created faster than with new | A class receives what it needs from outside.
Which collection keeps no repeats? | HashSet | ArrayList | LinkedList | An array | Adding an equal element changes nothing.
Two threads run count++ on a shared field. What can happen? | Updates are lost | The program won't compile | It runs twice as fast | Nothing | It is read, add and write, so use AtomicInteger or a lock.
# UX Design
Which interview question is best? | Tell me about the last time you did this | Would you use this? | Don't you like it? | Would you use an app that saves you time every day? | Past behaviour is a better guide than opinions about the future.
How many users find most big usability problems in one round? | About five | One | Fifty | Five hundred | Then fix them and test again.
What is wrong with showing errors only in red? | Some people can't see the colour difference | Red is ugly | It is too fast | Nothing | Add an icon and words.
What should an error message say? | What happened and how to fix it | An error code only | "Oops!" | The exact line of code where the problem started | People need the next step.
What is a design system for? | Consistent parts that are used again | A single poster | Choosing a laptop | Hiding code | Teams stop drawing the same button many times.
# Project Management
A task will be late. When do you say so? | As soon as you know | On the due date | After the due date | Only if asked | Early news leaves time for choices.
What makes a goal measurable? | A number and a date | A nice slogan | A long list | A clear sentence that everyone in the team likes | You can then tell whether it was met.
Someone adds work halfway through. What do you do? | Show what it moves, and agree on it | Say yes to everything | Ignore it | Accept it and make up the time with overtime | Scope, time and cost are linked.
What does an MVP test? | Whether people want the solution | The final design | The office network | The budget system | It is the smallest version that can teach you something.
Two features compete. What decides best? | Value to users compared with effort | Who asks loudest | Which is newer | Which of the two the largest customer mentioned last | Write the reason down, so it can be checked later.
# Agile
What is a sprint review for? | Showing finished work and getting feedback | Judging people | Writing contracts | Deciding who worked hardest during the sprint | The retrospective is about how the team works.
Who orders the product backlog in Scrum? | The product owner | The newest developer | The customer's lawyer | The Scrum Master | One person decides, after listening to many.
What makes a good user story? | A person, a need and a reason | Ten pages | A database table | A full description of the screens and the database | The reason lets the team suggest better answers.
What does limiting work in progress do? | Things finish faster | People have nothing to do | Quality falls | Costs double | Less switching and shorter queues.
What is a daily stand-up for? | Planning the day and finding blockers | Reporting hours to a boss | Solving every problem | Telling the manager how many hours each task took | Longer talks happen afterwards with those who need them.
# SEO
What should a page title do? | Say plainly what the page is about | Repeat one word ten times | Be empty | List every keyword the site would like to rank for | It is what people see in the results.
What does a noindex tag do? | Keeps the page out of search results | Speeds up the page | Hides the page from visitors | Tells search engines not to follow links on the page | A leftover noindex is a common reason for missing pages.
Traffic fell after a redesign that changed addresses. What was probably forgotten? | Redirects from the old addresses | A new logo | More pictures | A new date on every page so it looks fresh | Old links and rankings then lead nowhere.
Which content does best over time? | Content that answers the question fully | Copied content | Hidden text | Short pages that repeat the main keyword often | Useful pages earn links and return visits.
Where do you see the searches that show your site? | Google Search Console | The server room | Task Manager | A spreadsheet of guesses | It lists queries, clicks and positions.
# PPC
You pay Rs 5,000 for 100 clicks and 5 sales. What is the cost per sale? | Rs 1,000 | Rs 50 | Rs 500 | Rs 250 | 5,000 / 5 = 1,000.
What does a negative keyword do? | Stops ads for that search | Lowers your rating | Gives bad reviews | Shows the ad only when someone is unhappy | You stop paying for people who want something else.
Many clicks and no sales. Where do you look first? | The landing page and the searches | The logo | The office | The daily budget, which is probably too low | Either the wrong people come or the page loses them.
What does ROAS measure? | Revenue for each unit of ad spend | Clicks per day | Page speed | Profit left after all costs have been paid | It leaves out other costs, so it isn't profit.
How do you test two ads fairly? | Change one thing and run both together | Run one in May and one in June | Change everything | Run the first for a month, then the second for a month | Then the difference has one explanation.
# Customer Support
A customer is angry. What comes first? | Listen and show you understood the problem | Explain the policy | Transfer them | Ask them to calm down | People hear solutions only after they feel heard.
You don't know the answer. What do you say? | I'll find out and reply by a set time | Guess | Nothing | I think it should work if you try it again later | A clear time builds trust, as long as you keep it.
What makes a good ticket note? | What was tried and what happens next | "Called" | An opinion about the customer | The customer's words copied without any comment | The next person can continue without asking again.
Ten customers report the same thing. What do you do? | Raise it as one shared problem | Answer each and forget it | Close them | Wait for twenty | Fixing the cause ends all of them.
Which sign best warns that a customer may leave? | They use the product less and less | They ask for a feature | They pay on time | They write to support to ask how something works | Falling use comes before cancelling.
# Sales
What should most of a first call be? | Questions about the customer's situation | A full product tour | The price list | A complete tour of the product and all its features | You can't propose a fit you don't know.
"It is too expensive." What is a good reply? | Compared with what? | It isn't | Goodbye | Take 50% off | Find out whether it is budget, value or a rival offer.
What should every meeting end with? | An agreed next step and date | A joke | A longer slide deck | A promise to send more information at some point | Deals without a next step usually stall.
What makes a lead qualified? | A need, a budget and someone who can decide | A business card | A nice office | A person who downloaded something from the website | Without all three, time is better spent elsewhere.
You can't deliver a feature they want. What do you say? | That you can't, and what would work instead | That it is coming soon | Nothing | That it is planned, even when you are not sure | A false promise costs the customer later.
# HR
What makes an interview fair? | The same job-related questions for everyone | A friendly chat | Asking about family plans | A relaxed talk that goes wherever the candidate leads | You can then compare answers and not personalities.
Which question should you never ask a candidate? | Are you planning to have children? | Why this role? | What did you do last? | When can you start? | It has nothing to do with the job and is unlawful in many places.
What should a job advert list as required? | Only what the job truly needs | Every tool in the company | Twenty skills | Every tool the last person in the role ever used | Long lists put off good people.
A new person starts on Monday. What must be ready? | Access, a plan and someone to ask | A farewell card | The annual review | A contract to be signed at the end of the month | A poor first week is hard to repair.
Who may see an employee's medical note? | Only those who need it for their job | The whole team | Every manager | Any manager who wants to plan the coming weeks | Health data is private and protected by law.
# Accounting
What does every double entry have? | A debit and an equal credit | Two signatures | Two dates | One amount that is entered in two different years | The books always balance.
A company is profitable but has no cash. How? | Customers haven't paid yet | It is impossible | It has no costs | It recorded its costs before it recorded its sales | Profit counts sales when made, cash counts money received.
What is an asset? | Something of value the business owns | Money it owes | A yearly loss | The money a business still has to pay to others | What it owes is a liability.
What does depreciation do? | Spreads an asset's cost over its life | Raises its price | Pays a supplier | Lowers the amount that customers still have to pay | A machine helps to earn money for years, not only on day one.
Current assets are 200 and current liabilities 100. What is the current ratio? | 2.0 | 0.5 | 100 | 300 | It shows whether short-term debts can be paid.
"""


def _parse() -> dict[str, list[dict]]:
    out, skill = {}, ""
    for line in _TECH.strip().splitlines():
        if line.startswith("# "):
            skill = line[2:]
            out[skill] = []
            continue
        text, right, w1, w2, w3, why = [p.strip() for p in line.split(" | ")]
        out[skill].append({"id": "q:" + hashlib.sha1(text.encode()).hexdigest()[:10], "topic": skill, "text": text,
                           "options": [right, w1, w2, w3], "correct": right, "why": why})
    return out


TECH = _parse()
