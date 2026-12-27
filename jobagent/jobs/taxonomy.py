"""Known skills and cities, shared by resume reading and job matching."""
from __future__ import annotations

import re

# Each entry is "Canonical" or "Canonical=alias|alias".
_SKILLS = """
Python
Java
JavaScript=JS|ECMAScript
TypeScript
C++
C#
Golang=Go lang
Rust
Ruby
PHP
Swift
Kotlin
Scala
R Programming=RStudio
SQL
HTML=HTML5
CSS=CSS3
React=React.js|ReactJS
Angular=AngularJS
Vue.js=Vue|VueJS
Next.js=NextJS
Node.js=NodeJS|Node
Express.js=ExpressJS
Django
Flask
FastAPI
Spring Boot=SpringBoot|Spring Framework
.NET=ASP.NET|DotNet
Laravel
Rails=Ruby on Rails
Android
iOS
Flutter
React Native
Redux
Tailwind CSS=Tailwind
Bootstrap
jQuery
REST APIs=REST API|RESTful|REST
GraphQL
Microservices=Microservice
MySQL
PostgreSQL=Postgres
MongoDB
Redis
Oracle
SQL Server=MSSQL
SQLite
Elasticsearch
Snowflake
BigQuery
Databricks
AWS=Amazon Web Services
Azure
GCP=Google Cloud
Docker
Kubernetes=K8s
Terraform
Ansible
Jenkins
CI/CD=CICD
GitHub Actions
Git
Linux
DevOps
Kafka
RabbitMQ
Airflow
Spark=PySpark|Apache Spark
Hadoop
ETL
Data Analysis=Data Analytics
Data Engineering
Data Science
Data Visualization=Data Visualisation
Machine Learning=ML
Deep Learning
NLP=Natural Language Processing
Computer Vision
LLM=Large Language Models|Generative AI|GenAI
LangChain
RAG
TensorFlow
PyTorch
scikit-learn=sklearn
Pandas
NumPy
Statistics
Power BI=PowerBI
Tableau
Looker
Excel=MS Excel|Microsoft Excel|Advanced Excel
VBA
Selenium
Playwright
Cypress
Pytest
JUnit
Test Automation=Automation Testing|QA Automation
Manual Testing
API Testing
Postman
RPA
UiPath
Power Automate
Zapier
n8n
Web Scraping
Cybersecurity=Cyber Security|Information Security
Networking
Salesforce
SAP
ServiceNow
CRM
HubSpot
Zoho
Jira
Agile
Scrum
Project Management
Product Management
Business Analysis=Business Analyst
Stakeholder Management
Figma
Adobe Photoshop=Photoshop
Adobe Illustrator=Illustrator
Canva
UI/UX=UX Design|UI Design
WordPress
Shopify
SEO
SEM
PPC=Pay Per Click
Google Ads=AdWords
Google Analytics=GA4
Meta Ads=Facebook Ads
Amazon PPC=Amazon Ads|Amazon Advertising
Amazon Seller Central=Seller Central|Amazon FBA|FBA
E-commerce=Ecommerce
Digital Marketing
Content Marketing
Email Marketing
Social Media Marketing=SMM
Copywriting
Content Writing
Sales
Business Development
Lead Generation
Customer Support=Customer Service
Accounting
Bookkeeping
Financial Analysis
Financial Modeling=Financial Modelling
Taxation=GST
Tally
QuickBooks
Payroll
Recruitment=Talent Acquisition
Human Resources
Supply Chain
Inventory Management
Logistics
Procurement
Operations Management
Data Entry
Objective-C
Dart
Perl
Bash=Shell Scripting|Shell Script
PowerShell
MATLAB
Groovy
Elixir
Haskell
Svelte
Nuxt.js=NuxtJS
Nest.js=NestJS
Spring MVC
Hibernate
Entity Framework
ASP.NET Core
Jetpack Compose
SwiftUI
Xamarin
Ionic
Sass=SCSS
Webpack
Vite
Storybook
Jest
Mocha
Material UI=MUI
WebSockets=WebSocket
gRPC
OAuth=OAuth2
JWT
SOAP
Swagger=OpenAPI
Celery
DynamoDB
Cassandra
Neo4j
MariaDB
Firebase
Supabase
Pinecone
Vector Databases=Vector DB|Vector Database
Redshift
dbt
Informatica
Talend
Data Warehousing=Data Warehouse
Data Modeling=Data Modelling
Data Governance
Data Pipelines=Data Pipeline
Apache Beam
Apache Flink=Flink
Hive
Kubeflow
MLflow
SageMaker
Hugging Face=HuggingFace
OpenCV
Keras
XGBoost
Prompt Engineering
Generative AI Tools
A/B Testing=AB Testing
Time Series
Predictive Modeling=Predictive Modelling
Reinforcement Learning
MLOps
LLMOps
EC2
S3
CloudFormation
Google Cloud Platform
Azure DevOps
Helm
Prometheus
Grafana
Datadog
Splunk
ELK Stack=ELK
Nginx
Load Balancing
Serverless
Infrastructure as Code=IaC
GitLab CI
CircleCI
Bitbucket
SVN=Subversion
Unix
Windows Server
Active Directory
VMware
Virtualization=Virtualisation
Cloud Computing
System Administration=Sysadmin
Site Reliability Engineering=SRE
TCP/IP
DNS
VPN
Firewall
Penetration Testing=Pentesting|Ethical Hacking
SIEM
Vulnerability Assessment
Network Security
Cloud Security
Incident Response
GDPR
ISO 27001
SOC 2
Risk Management
Load Testing=Performance Testing
JMeter
Appium
TestNG
Cucumber
BDD
TDD=Test Driven Development
Unit Testing
Integration Testing
Regression Testing
UAT=User Acceptance Testing
Bug Tracking
Confluence
Trello
Asana
Microsoft Office=MS Office
PowerPoint=MS PowerPoint
Outlook
Google Sheets
Google Workspace=G Suite
SharePoint
Power Apps
Power Query
DAX
SSRS
SSIS
Qlik=QlikView|Qlik Sense
Alteryx
SAS
SPSS
Minitab
Six Sigma=Lean Six Sigma
Kanban
SDLC
PMP
Prince2
Requirements Gathering
User Stories
Product Roadmap
Wireframing=Wireframes
User Research
Design Thinking
Adobe XD
InVision
Adobe Premiere Pro=Premiere Pro
After Effects
Video Editing
Motion Graphics
Graphic Design
3D Modeling
AutoCAD
SolidWorks
Revit
CATIA
ANSYS
PLC
SCADA
Embedded Systems=Embedded C
IoT=Internet of Things
Arduino
Raspberry Pi
VLSI
Verilog
FPGA
Blockchain
Solidity
Smart Contracts
Web3
Unreal Engine
Game Development
AR/VR=Augmented Reality|Virtual Reality
Technical Writing
Public Relations=PR
Influencer Marketing
Affiliate Marketing
Marketing Automation
Marketing Analytics
Brand Management
Market Research
Competitor Analysis
Conversion Rate Optimization=CRO
Mailchimp
Klaviyo
Semrush
Ahrefs
Google Tag Manager=GTM
Google Search Console
LinkedIn Ads
TikTok Ads
YouTube Ads
Amazon Listing Optimization=Listing Optimization
Amazon A+ Content=A+ Content
Helium 10
Jungle Scout
Walmart Marketplace
Flipkart
Dropshipping
Account Management
Client Relationship Management=Client Management
Cold Calling
Negotiation
Salesforce CRM
B2B Sales
B2C Sales
Inside Sales
Telecalling
Customer Success
Customer Experience
Zendesk
Freshdesk
Call Center=Call Centre|BPO
Technical Support
Help Desk=Helpdesk
Accounts Payable
Accounts Receivable
General Ledger
Reconciliation
Financial Reporting
Cost Accounting
GAAP
IFRS
Income Tax
TDS
Zoho Books
Xero
SAP FICO=SAP FI|SAP CO
Investment Banking
Equity Research
Credit Analysis
Underwriting
Talent Management
Employee Engagement
Payroll Processing
Performance Management
Training and Development=L&D
Warehouse Management
Vendor Management
Demand Planning
Inventory Control
Order Management
Fleet Management
Quality Assurance=QA
Quality Control=QC
Food Safety
Clinical Research
Patient Care
Nursing
Pharmacovigilance
Medical Coding
Curriculum Development
ROS=ROS2|ROS 2|Robot Operating System
Gazebo
MoveIt
SLAM
Motion Planning
Path Planning
Sensor Fusion
Kinematics=Inverse Kinematics
Control Systems=Control Theory
RTOS=FreeRTOS|Zephyr RTOS
Firmware=Firmware Development
MQTT
ESP32
STM32
Modbus
CAN Bus
PCB Design=Altium|KiCad
LiDAR
Simulink
Wireshark
"""

ALIASES: dict[str, str] = {}
for _line in _SKILLS.strip().splitlines():
    _name, _, _rest = _line.partition("=")
    for _a in [_name, *filter(None, _rest.split("|"))]:
        ALIASES[_a.lower()] = _name

# One combined pattern is far faster than one search per skill. Longest first, so
# "React Native" wins over "React". Boundaries allow names like C++, C# and .NET.
_RX = re.compile(r"(?<![A-Za-z0-9+#])(" + "|".join(
    re.escape(a) for a in sorted(ALIASES, key=len, reverse=True)) + r")(?![A-Za-z0-9+#])", re.I)

# Words that are also ordinary English and need their exact capitals.
_CASE_SENSITIVE = {"go lang": None, "rest": "REST", "node": "Node", "rag": "RAG", "ml": "ML", "sap": "SAP",
                   "swift": "Swift", "spark": "Spark", "rails": "Rails", "rust": "Rust",
                   "ros": "ROS", "slam": "SLAM", "gazebo": "Gazebo", "zephyr": "Zephyr"}


def extract_skills(text: str) -> list[str]:
    found: dict[str, None] = {}
    for m in _RX.finditer(text or ""):
        word = m.group(1)
        exact = _CASE_SENSITIVE.get(word.lower())
        if exact and word not in (exact, exact.upper()):
            continue
        found[ALIASES[word.lower()]] = None
    return list(found)


CITIES = [
    "Bengaluru", "Bangalore", "Hyderabad", "Chennai", "Mumbai", "Pune", "New Delhi", "Delhi", "Noida", "Gurugram",
    "Gurgaon", "Kolkata", "Ahmedabad", "Jaipur", "Kochi", "Coimbatore", "Indore", "Chandigarh", "Visakhapatnam",
    "Vijayawada", "Guntur", "Tirupati", "Nellore", "Warangal", "Mysuru", "Mysore", "Nagpur", "Surat", "Lucknow",
    "Bhubaneswar", "Trivandrum", "Thiruvananthapuram", "Madurai", "India",
    "London", "Berlin", "Dublin", "Amsterdam", "Singapore", "Dubai", "Toronto", "Sydney", "New York",
    "San Francisco", "Seattle", "Austin", "Boston", "Chicago",
]
INDIAN_PLACES = {c.lower() for c in CITIES[:CITIES.index("India") + 1]}
CITY_SYNONYMS = [{"bengaluru", "bangalore"}, {"gurugram", "gurgaon"}, {"mysuru", "mysore"},
                 {"trivandrum", "thiruvananthapuram"}, {"delhi", "new delhi"}]
