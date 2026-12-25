"""Curated multi-domain skills taxonomy with safe regex matching and alias normalization."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Pattern


@dataclass(frozen=True)
class SkillSpec:
    name: str
    category: str
    aliases: tuple[str, ...]
    case_sensitive: bool = False


# Organized by domain category for rich breakdown charts and ATS diagnostics.
SKILL_SPECS: tuple[SkillSpec, ...] = (
    # Programming Languages
    SkillSpec("Python", "Languages", ("python", "python3", "py")),
    SkillSpec("JavaScript", "Languages", ("javascript", "ecmascript", "es6", "es2020")),
    SkillSpec("TypeScript", "Languages", ("typescript",)),
    SkillSpec("Java", "Languages", ("java", "core java", "java 17", "java 21")),
    SkillSpec("Go", "Languages", ("golang",)),
    SkillSpec("Go", "Languages", ("Go",), case_sensitive=True),
    SkillSpec("Rust", "Languages", ("rust", "rustlang")),
    SkillSpec("C++", "Languages", ("c++", "cpp")),
    SkillSpec("C#", "Languages", ("c#", "csharp")),
    SkillSpec("C", "Languages", ("C programming", "C language", "ANSI C")),
    SkillSpec("Ruby", "Languages", ("ruby",)),
    SkillSpec("PHP", "Languages", ("php",)),
    SkillSpec("Swift", "Languages", ("swift",)),
    SkillSpec("Kotlin", "Languages", ("kotlin",)),
    SkillSpec("Scala", "Languages", ("scala",)),
    SkillSpec("R", "Languages", ("R programming", "RStudio", "tidyverse")),
    SkillSpec("SQL", "Languages", ("sql", "t-sql", "pl/sql", "plsql")),
    SkillSpec("Bash / Shell", "Languages", ("bash", "shell scripting", "zsh", "powershell")),
    SkillSpec("HTML", "Languages", ("html", "html5")),
    SkillSpec("CSS", "Languages", ("css", "css3", "scss", "sass", "less")),

    # Frontend & UI
    SkillSpec("React", "Frontend", ("react", "react.js", "reactjs")),
    SkillSpec("Next.js", "Frontend", ("next.js", "nextjs")),
    SkillSpec("Vue.js", "Frontend", ("vue", "vue.js", "vuejs", "nuxt", "nuxt.js")),
    SkillSpec("Angular", "Frontend", ("angular", "angularjs")),
    SkillSpec("Svelte", "Frontend", ("svelte", "sveltekit")),
    SkillSpec("Tailwind CSS", "Frontend", ("tailwind", "tailwind css", "tailwindcss")),
    SkillSpec("Redux", "Frontend", ("redux", "redux toolkit", "rtk")),
    SkillSpec("Webpack / Vite", "Frontend", ("webpack", "vite", "esbuild", "rollup")),
    SkillSpec("Responsive Design", "Frontend", ("responsive design", "mobile-first", "responsive web")),
    SkillSpec("Web Accessibility", "Frontend", ("accessibility", "a11y", "wcag", "aria")),
    SkillSpec("Figma", "Frontend", ("figma",)),
    SkillSpec("UI/UX Design", "Frontend", ("ui/ux", "ux design", "ui design", "design systems", "wireframing")),
    SkillSpec("Three.js", "Frontend", ("three.js", "threejs", "webgl")),

    # Backend & APIs
    SkillSpec("Node.js", "Backend & APIs", ("node.js", "nodejs")),
    SkillSpec("Express.js", "Backend & APIs", ("express", "express.js", "expressjs")),
    SkillSpec("FastAPI", "Backend & APIs", ("fastapi", "fast api")),
    SkillSpec("Django", "Backend & APIs", ("django", "django rest framework", "drf")),
    SkillSpec("Flask", "Backend & APIs", ("flask",)),
    SkillSpec("Spring Boot", "Backend & APIs", ("spring boot", "spring framework", "spring")),
    SkillSpec(".NET", "Backend & APIs", (".net", "dotnet", "asp.net", "asp.net core")),
    SkillSpec("Ruby on Rails", "Backend & APIs", ("ruby on rails", "rails")),
    SkillSpec("Laravel", "Backend & APIs", ("laravel",)),
    SkillSpec("REST APIs", "Backend & APIs", ("rest api", "rest apis", "restful", "restful api", "restful apis")),
    SkillSpec("GraphQL", "Backend & APIs", ("graphql", "apollo")),
    SkillSpec("gRPC", "Backend & APIs", ("grpc", "protobuf", "protocol buffers")),
    SkillSpec("WebSockets", "Backend & APIs", ("websocket", "websockets", "socket.io")),
    SkillSpec("Microservices", "Backend & APIs", ("microservices", "microservice architecture", "event-driven")),
    SkillSpec("Message Queues", "Backend & APIs", ("kafka", "apache kafka", "rabbitmq", "sqs", "celery", "pub/sub")),
    SkillSpec("System Design", "Backend & APIs", ("system design", "distributed systems", "high availability", "scalability")),

    # Databases & Data Stores
    SkillSpec("PostgreSQL", "Databases", ("postgresql", "postgres", "psql")),
    SkillSpec("MySQL", "Databases", ("mysql", "mariadb")),
    SkillSpec("SQLite", "Databases", ("sqlite",)),
    SkillSpec("MongoDB", "Databases", ("mongodb", "mongo")),
    SkillSpec("Redis", "Databases", ("redis",)),
    SkillSpec("Elasticsearch", "Databases", ("elasticsearch", "opensearch", "elastic search")),
    SkillSpec("DynamoDB", "Databases", ("dynamodb",)),
    SkillSpec("Cassandra", "Databases", ("cassandra",)),
    SkillSpec("Snowflake", "Databases", ("snowflake",)),
    SkillSpec("BigQuery", "Databases", ("bigquery", "big query")),
    SkillSpec("SQL Server", "Databases", ("sql server", "mssql")),
    SkillSpec("Oracle DB", "Databases", ("oracle db", "oracle database")),
    SkillSpec("Vector Databases", "Databases", ("pinecone", "weaviate", "qdrant", "chroma", "chromadb", "pgvector", "faiss")),

    # Data Science, ML & AI
    SkillSpec("Machine Learning", "Data & AI", ("machine learning", "ml engineering", "mlops")),
    SkillSpec("Machine Learning", "Data & AI", ("ML",), case_sensitive=True),
    SkillSpec("Deep Learning", "Data & AI", ("deep learning", "neural networks", "cnn", "rnn", "transformers")),
    SkillSpec("NLP", "Data & AI", ("nlp", "natural language processing", "text mining")),
    SkillSpec("LLMs & GenAI", "Data & AI", ("llm", "llms", "large language model", "large language models", "generative ai", "genai")),
    SkillSpec("RAG", "Data & AI", ("retrieval augmented generation", "retrieval-augmented generation")),
    SkillSpec("RAG", "Data & AI", ("RAG",), case_sensitive=True),
    SkillSpec("LangChain", "Data & AI", ("langchain", "langgraph", "llamaindex")),
    SkillSpec("PyTorch", "Data & AI", ("pytorch",)),
    SkillSpec("TensorFlow", "Data & AI", ("tensorflow", "keras")),
    SkillSpec("scikit-learn", "Data & AI", ("scikit-learn", "sklearn")),
    SkillSpec("Pandas", "Data & AI", ("pandas",)),
    SkillSpec("NumPy", "Data & AI", ("numpy",)),
    SkillSpec("Apache Spark", "Data & AI", ("apache spark", "pyspark", "spark")),
    SkillSpec("Airflow", "Data & AI", ("apache airflow", "airflow")),
    SkillSpec("dbt", "Data & AI", ("dbt",)),
    SkillSpec("Data Visualization", "Data & AI", ("tableau", "power bi", "powerbi", "looker", "matplotlib", "plotly", "seaborn")),
    SkillSpec("ETL / Data Pipelines", "Data & AI", ("etl", "elt", "data pipeline", "data pipelines", "data engineering")),
    SkillSpec("A/B Testing", "Data & AI", ("a/b testing", "ab testing", "experimentation", "hypothesis testing")),
    SkillSpec("Statistics", "Data & AI", ("statistics", "statistical modeling", "regression", "probability")),
    SkillSpec("OpenAI / Gemini API", "Data & AI", ("openai api", "gemini api", "anthropic", "claude api", "hugging face", "huggingface")),

    # Cloud & DevOps
    SkillSpec("AWS", "Cloud & DevOps", ("aws", "amazon web services", "ec2", "s3", "aws lambda", "ecs", "eks", "cloudformation")),
    SkillSpec("Google Cloud", "Cloud & DevOps", ("gcp", "google cloud", "google cloud platform", "cloud run", "gke")),
    SkillSpec("Azure", "Cloud & DevOps", ("azure", "microsoft azure", "aks")),
    SkillSpec("Docker", "Cloud & DevOps", ("docker", "containerization", "containers")),
    SkillSpec("Kubernetes", "Cloud & DevOps", ("kubernetes", "k8s", "helm")),
    SkillSpec("Terraform", "Cloud & DevOps", ("terraform", "infrastructure as code", "iac", "pulumi")),
    SkillSpec("CI/CD", "Cloud & DevOps", ("ci/cd", "cicd", "continuous integration", "continuous delivery", "continuous deployment")),
    SkillSpec("GitHub Actions", "Cloud & DevOps", ("github actions", "gitlab ci", "jenkins", "circleci")),
    SkillSpec("Git", "Cloud & DevOps", ("git", "github", "gitlab", "bitbucket")),
    SkillSpec("Linux", "Cloud & DevOps", ("linux", "ubuntu", "unix", "debian")),
    SkillSpec("Nginx", "Cloud & DevOps", ("nginx", "reverse proxy", "load balancing")),
    SkillSpec("Observability", "Cloud & DevOps", ("prometheus", "grafana", "datadog", "opentelemetry", "sentry", "new relic", "cloudwatch", "elk")),
    SkillSpec("Serverless", "Cloud & DevOps", ("serverless", "aws lambda", "cloud functions")),

    # Testing & Security
    SkillSpec("Unit & Integration Testing", "Testing & Security", ("unit testing", "integration testing", "tdd", "test-driven development")),
    SkillSpec("Pytest", "Testing & Security", ("pytest", "unittest")),
    SkillSpec("Jest / Vitest", "Testing & Security", ("jest", "vitest", "mocha", "chai")),
    SkillSpec("Playwright / Cypress", "Testing & Security", ("playwright", "cypress", "selenium", "e2e testing", "end-to-end testing")),
    SkillSpec("OAuth / JWT", "Testing & Security", ("oauth", "oauth2", "jwt", "oidc", "sso", "rbac", "authentication", "authorization")),
    SkillSpec("Application Security", "Testing & Security", ("owasp", "cybersecurity", "penetration testing", "devsecops", "encryption", "tls", "ssl")),
    SkillSpec("Performance Optimization", "Testing & Security", ("performance optimization", "profiling", "caching", "latency", "load testing", "k6", "jmeter")),

    # Product, Process & Soft Skills
    SkillSpec("Agile / Scrum", "Leadership & Process", ("agile", "scrum", "kanban", "sprint planning")),
    SkillSpec("Jira / Linear", "Leadership & Process", ("jira", "linear", "confluence", "notion", "asana")),
    SkillSpec("Technical Leadership", "Leadership & Process", ("tech lead", "technical leadership", "mentoring", "mentorship", "code review", "code reviews")),
    SkillSpec("Cross-functional Collaboration", "Leadership & Process", ("cross-functional", "stakeholder management", "stakeholders", "collaboration")),
    SkillSpec("Product Thinking", "Leadership & Process", ("product roadmap", "roadmap", "kpi", "kpis", "okr", "okrs", "user research")),
    SkillSpec("Technical Writing", "Leadership & Process", ("technical writing", "documentation", "api documentation", "rfc", "adr")),
    SkillSpec("Communication", "Leadership & Process", ("communication skills", "excellent communication", "strong communication", "presentations")),
    SkillSpec("Problem Solving", "Leadership & Process", ("problem solving", "problem-solving", "analytical skills", "troubleshooting", "debugging")),
    SkillSpec("Project Management", "Leadership & Process", ("project management", "delivery management", "risk management")),

    # Mobile
    SkillSpec("React Native", "Mobile", ("react native",)),
    SkillSpec("Flutter", "Mobile", ("flutter",)),
    SkillSpec("iOS Development", "Mobile", ("ios", "swiftui", "uikit", "xcode")),
    SkillSpec("Android Development", "Mobile", ("android", "jetpack compose")),
)


def _compile_alias(alias: str, case_sensitive: bool) -> Pattern[str]:
    """Compile a boundary-safe regex that handles punctuation-rich tech tokens (C++, C#, .NET, CI/CD)."""
    escaped = re.escape(alias)
    left = r"(?<![A-Za-z0-9_])" if not alias[0].isalnum() else r"\b"
    right = r"(?![A-Za-z0-9_+#])" if not alias[-1].isalnum() else r"\b(?![+#])"
    # Prevent "Java" from matching "JavaScript" (already handled by \b) and "R" / "C" false positives.
    # Also avoid matching "git" inside "digital" (handled by \b).
    flags = 0 if case_sensitive else re.IGNORECASE
    return re.compile(f"{left}{escaped}{right}", flags)


# Pre-compiled list: (canonical_name, category, tuple_of_patterns)
_COMPILED_SKILLS: list[tuple[str, str, list[Pattern[str]]]] = []
_SKILL_CATEGORY_MAP: dict[str, str] = {}

for _spec in SKILL_SPECS:
    patterns = [_compile_alias(alias, _spec.case_sensitive) for alias in _spec.aliases]
    _COMPILED_SKILLS.append((_spec.name, _spec.category, patterns))
    _SKILL_CATEGORY_MAP[_spec.name] = _spec.category


def extract_skills(text: str) -> dict[str, dict]:
    """Extract normalized skills with total occurrence count and category.

    Returns mapping: {skill_name: {"count": int, "category": str}}
    """
    results: dict[str, dict] = {}
    for name, category, patterns in _COMPILED_SKILLS:
        count = 0
        for pattern in patterns:
            count += len(pattern.findall(text))
        if count > 0:
            if name in results:
                results[name]["count"] += count
            else:
                results[name] = {"count": count, "category": category}
    return results


def get_skill_category(skill_name: str) -> str:
    """Return the category label for a canonical skill name."""
    return _SKILL_CATEGORY_MAP.get(skill_name, "Other")


def get_skill_patterns(skill_name: str) -> list[Pattern[str]]:
    """Return compiled regex patterns associated with a canonical skill name."""
    patterns: list[Pattern[str]] = []
    for name, _cat, compiled in _COMPILED_SKILLS:
        if name == skill_name:
            patterns.extend(compiled)
    return patterns

