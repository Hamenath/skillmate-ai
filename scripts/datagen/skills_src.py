# (name, category, aliases) ; slug derived
S = []
def add(cat, rows):
    for r in rows:
        if isinstance(r, str):
            S.append((r, cat, []))
        else:
            S.append((r[0], cat, list(r[1:])))

add("languages", [
    ("Python", "python3", "py"), ("Java", "core java", "java se"), ("JavaScript", "js", "ecmascript", "es6"),
    ("TypeScript", "ts"), ("C", "c language", "ansi c"), ("C++", "cpp", "c plus plus"), ("C#", "csharp", "c sharp"),
    ("Go", "golang"), ("Rust", "rust-lang"), ("Kotlin",), ("Swift",), ("Ruby",), ("PHP",), ("Scala",),
    ("R", "r language", "r programming"), ("MATLAB",), ("Bash", "shell scripting", "shell", "bash scripting"),
    ("PowerShell",), ("Perl",), ("Dart",), ("Julia",), ("Haskell",), ("Elixir",), ("Lua",),
    ("Objective-C", "objc"), ("Groovy",), ("VBA", "excel vba"), ("Solidity",), ("Assembly", "asm"),
    ("SQL", "structured query language"), ("HTML", "html5"), ("CSS", "css3"), ("Clojure",), ("F#", "fsharp"),
])
add("web", [
    ("React", "reactjs", "react.js"), ("Angular", "angularjs", "angular.js"), ("Vue.js", "vue", "vuejs"),
    ("Svelte", "sveltekit"), ("Next.js", "nextjs"), ("Nuxt.js", "nuxt"), ("Node.js", "nodejs", "node"),
    ("Express.js", "express", "expressjs"), ("NestJS", "nest.js"), ("Django", "django rest framework", "drf"),
    ("Flask",), ("FastAPI", "fast api"), ("Spring Boot", "springboot", "spring"), ("ASP.NET", "asp.net core", ".net core", "dotnet"),
    ("Ruby on Rails", "rails", "ror"), ("Laravel",), ("REST APIs", "rest", "restful apis", "rest api", "restful"),
    ("GraphQL", "apollo graphql"), ("gRPC",), ("WebSockets", "websocket", "socket.io"), ("Tailwind CSS", "tailwind", "tailwindcss"),
    ("Bootstrap",), ("Sass", "scss"), ("Redux", "redux toolkit"), ("Zustand",), ("jQuery",), ("Webpack",), ("Vite",),
    ("Responsive Design", "responsive web design", "mobile-first design"), ("Web Accessibility", "a11y", "wcag", "accessibility"),
    ("Web Performance", "core web vitals", "lighthouse"), ("OAuth", "oauth2", "oauth 2.0", "openid connect", "oidc"),
    ("JWT", "json web token", "json web tokens"), ("Microservices", "microservice architecture"),
    ("API Design", "api development"), ("Server-Side Rendering", "ssr"), ("Progressive Web Apps", "pwa"),
    ("HTTP", "http protocol", "https"), ("DOM Manipulation", "dom"), ("Browser DevTools", "chrome devtools"),
    ("Material UI", "mui"), ("shadcn/ui", "shadcn"), ("React Query", "tanstack query"), ("Three.js", "threejs"),
    ("WebAssembly", "wasm"), ("Storybook",),
])
add("mobile", [
    ("Android", "android development", "android sdk"), ("iOS Development", "ios"), ("React Native",), ("Flutter",),
    ("Jetpack Compose",), ("SwiftUI",), ("Xamarin",), ("Ionic",),
])
add("databases", [
    ("PostgreSQL", "postgres", "psql"), ("MySQL",), ("SQLite",), ("Oracle Database", "oracle db", "oracle", "pl/sql"),
    ("Microsoft SQL Server", "mssql", "sql server", "t-sql"), ("MongoDB", "mongo"), ("Redis",), ("Cassandra", "apache cassandra"),
    ("DynamoDB", "aws dynamodb"), ("Elasticsearch", "elastic search", "opensearch"), ("Neo4j",), ("Firebase", "firestore"),
    ("Supabase",), ("pgvector",), ("Pinecone",), ("Vector Databases", "vector db", "vector database", "weaviate", "qdrant", "milvus", "chromadb"),
    ("Database Design", "data modeling", "schema design", "er diagrams"), ("Database Indexing", "indexing", "query optimization"),
    ("ORM", "sqlalchemy", "hibernate", "prisma", "sequelize", "typeorm"), ("Snowflake",), ("BigQuery", "google bigquery"),
    ("Redshift", "amazon redshift"), ("Database Normalization", "normalization"), ("Transactions & ACID", "acid", "transactions"),
    ("NoSQL",), ("ClickHouse",), ("Database Migrations", "alembic", "flyway", "liquibase"),
])
add("data", [
    ("Pandas",), ("NumPy", "numpy"), ("Microsoft Excel", "excel", "ms excel", "advanced excel"), ("Power BI", "powerbi", "microsoft power bi"),
    ("Tableau",), ("Looker", "looker studio", "google data studio"), ("Data Visualization", "data viz", "dataviz"),
    ("Matplotlib",), ("Seaborn",), ("Plotly",), ("Data Cleaning", "data wrangling", "data preprocessing", "data munging"),
    ("Exploratory Data Analysis", "eda"), ("Statistics", "statistical analysis", "descriptive statistics", "inferential statistics"),
    ("Probability",), ("Hypothesis Testing", "a/b testing", "ab testing", "a/b tests"), ("ETL", "elt", "etl pipelines", "data pipelines"),
    ("Apache Spark", "spark", "pyspark"), ("Hadoop", "apache hadoop", "hdfs", "mapreduce"), ("Apache Kafka", "kafka"),
    ("Apache Airflow", "airflow"), ("dbt", "data build tool"), ("Data Warehousing", "data warehouse", "dimensional modeling", "star schema"),
    ("Google Sheets",), ("Jupyter", "jupyter notebook", "jupyterlab", "notebooks"), ("Web Scraping", "beautifulsoup", "scrapy", "selenium scraping"),
    ("Polars",), ("Dask",), ("Time Series Analysis", "time series", "forecasting"), ("Data Storytelling",),
    ("KPI Reporting", "kpis", "dashboards", "dashboarding"), ("SAS",), ("SPSS",), ("Apache Flink", "flink"),
    ("Data Governance", "data quality"), ("Linear Algebra",), ("Calculus",), ("Regression Analysis", "regression"),
])
add("ml", [
    ("Machine Learning", "ml", "machine-learning"), ("Deep Learning", "dl"), ("scikit-learn", "sklearn", "scikit learn"),
    ("TensorFlow", "tf", "tensorflow 2"), ("Keras",), ("PyTorch", "torch"), ("JAX",), ("XGBoost", "lightgbm", "catboost", "gradient boosting"),
    ("Natural Language Processing", "nlp", "natural language processing (nlp)"), ("Computer Vision", "cv", "image processing"),
    ("OpenCV",), ("Neural Networks", "ann", "artificial neural networks"), ("Convolutional Neural Networks", "cnn", "cnns"),
    ("Recurrent Neural Networks", "rnn", "lstm", "gru"), ("Transformers", "transformer models", "attention mechanism"),
    ("Hugging Face", "huggingface", "hf transformers"), ("Large Language Models", "llm", "llms", "large language model"),
    ("Prompt Engineering", "prompting"), ("Retrieval-Augmented Generation", "rag"), ("LangChain",), ("LlamaIndex", "llama index"),
    ("Fine-tuning", "fine tuning", "lora", "peft"), ("Embeddings", "text embeddings", "vector embeddings"),
    ("Feature Engineering", "feature selection"), ("Model Evaluation", "cross-validation", "model validation", "evaluation metrics"),
    ("Supervised Learning", "classification"), ("Unsupervised Learning", "clustering", "k-means"), ("Reinforcement Learning", "rl"),
    ("Recommender Systems", "recommendation systems", "collaborative filtering"), ("MLOps", "ml ops"), ("MLflow",),
    ("Model Deployment", "model serving", "ml deployment"), ("spaCy", "spacy"), ("NLTK",), ("Generative AI", "genai", "gen ai"),
    ("AI Agents", "agentic ai", "llm agents", "tool calling"), ("OpenAI API", "openai", "gpt api", "chatgpt api"),
    ("Gemini API", "google gemini"), ("Diffusion Models", "stable diffusion"), ("Weights & Biases", "wandb"),
    ("Hyperparameter Tuning", "optuna", "grid search"), ("Data Augmentation",), ("ONNX",), ("LLM Evaluation", "evals", "llm evals"),
    ("Kubeflow",), ("Vertex AI", "google vertex ai"), ("Amazon SageMaker", "sagemaker"), ("Statistical Modeling",),
])
add("cloud", [
    ("AWS", "amazon web services"), ("Microsoft Azure", "azure"), ("Google Cloud", "gcp", "google cloud platform"),
    ("AWS EC2", "ec2"), ("AWS S3", "s3", "amazon s3"), ("AWS Lambda", "lambda"), ("AWS IAM", "iam"), ("AWS RDS", "rds"),
    ("AWS VPC", "vpc"), ("CloudFormation", "aws cloudformation"), ("Serverless", "serverless architecture", "faas"),
    ("Azure Functions",), ("Cloud Run", "google cloud run"), ("Heroku",), ("Vercel",), ("Netlify",), ("Cloudflare",),
    ("DigitalOcean",), ("Cloud Networking", "load balancers", "cdn"), ("Cloud Security", "cloud iam"),
    ("Cost Optimization", "finops", "cloud cost optimization"), ("High Availability", "fault tolerance", "disaster recovery"),
    ("Azure DevOps",), ("AWS ECS", "ecs", "fargate"), ("AWS EKS", "eks"), ("GKE", "google kubernetes engine"),
])
add("devops", [
    ("Docker", "containers", "containerization", "dockerfile"), ("Kubernetes", "k8s"), ("Helm",), ("Terraform", "iac", "infrastructure as code"),
    ("Ansible",), ("Jenkins",), ("GitHub Actions", "gh actions"), ("GitLab CI", "gitlab ci/cd"), ("CI/CD", "ci cd", "continuous integration", "continuous delivery", "continuous deployment"),
    ("Linux", "unix", "ubuntu", "linux administration"), ("Nginx",), ("Apache HTTP Server", "apache httpd"),
    ("Prometheus",), ("Grafana",), ("ELK Stack", "elk", "logstash", "kibana"), ("Monitoring & Logging", "observability", "monitoring", "logging"),
    ("Site Reliability Engineering", "sre"), ("Networking", "tcp/ip", "dns", "computer networks", "networking fundamentals"),
    ("Docker Compose",), ("ArgoCD", "argo cd", "gitops"), ("Vagrant",), ("Puppet",), ("Chef",), ("Service Mesh", "istio", "linkerd"),
    ("Incident Management", "on-call", "postmortems"), ("Load Balancing",), ("Caching", "cache", "memcached"),
    ("Message Queues", "rabbitmq", "message broker", "sqs", "pub/sub"), ("Celery",), ("OpenTelemetry", "otel", "distributed tracing"),
])
add("tools", [
    ("Git", "version control", "git version control"), ("GitHub",), ("GitLab",), ("Bitbucket",), ("Jira",), ("Confluence",),
    ("Postman", "api testing tools"), ("VS Code", "visual studio code", "vscode"), ("IntelliJ IDEA", "intellij"),
    ("Figma",), ("Notion",), ("Trello",), ("Slack",), ("Linux Command Line", "cli", "command line", "terminal"),
    ("Vim", "neovim"), ("Regex", "regular expressions"), ("Swagger", "openapi", "openapi specification"),
    ("Maven",), ("Gradle",), ("npm", "yarn", "pnpm"), ("pip", "poetry", "uv", "conda"), ("Streamlit",), ("Gradio",),
    ("Google Colab", "colab"), ("Kaggle",),
])
add("testing", [
    ("Unit Testing", "unit tests"), ("Integration Testing", "integration tests"), ("End-to-End Testing", "e2e testing", "e2e tests"),
    ("Test Automation", "automation testing", "automated testing"), ("Manual Testing", "manual qa"), ("Selenium", "selenium webdriver"),
    ("Cypress",), ("Playwright",), ("pytest", "py.test"), ("JUnit",), ("TestNG",), ("Jest",), ("Vitest",), ("Mocha", "chai"),
    ("API Testing", "rest assured", "api test automation"), ("Performance Testing", "load testing", "jmeter", "locust", "k6"),
    ("Test Planning", "test plans", "test strategy"), ("Test Case Design", "test cases", "boundary value analysis", "equivalence partitioning"),
    ("Bug Tracking", "defect tracking", "defect management"), ("Regression Testing",), ("Mobile Testing", "appium"),
    ("BDD", "cucumber", "gherkin", "behavior driven development"), ("TDD", "test driven development"),
    ("Software Testing Life Cycle", "stlc", "sdlc"), ("Security Testing", "penetration testing", "pentesting"), ("Mocking", "mocks", "test doubles"),
    ("Code Coverage",), ("Accessibility Testing", "axe"),
])
add("security", [
    ("Application Security", "appsec", "secure coding"), ("OWASP Top 10", "owasp"), ("Cryptography", "encryption", "hashing"),
    ("Authentication", "authn", "auth"), ("Authorization", "authz", "rbac", "access control"), ("Network Security", "firewalls"),
    ("Secrets Management", "vault", "hashicorp vault"), ("Vulnerability Scanning", "sast", "dast", "dependency scanning"),
])
add("cs-fundamentals", [
    ("Data Structures", "ds", "data structures and algorithms", "dsa"), ("Algorithms", "algorithm design"),
    ("Object-Oriented Programming", "oop", "oops", "object oriented programming"), ("Design Patterns",),
    ("System Design", "distributed systems", "scalability"), ("Operating Systems", "os"), ("Computer Architecture",),
    ("Concurrency", "multithreading", "async programming", "asyncio", "parallel programming"),
    ("Functional Programming",), ("Clean Code", "code quality", "refactoring"), ("SOLID Principles", "solid"),
    ("Complexity Analysis", "big o", "time complexity"), ("Low-Level Design", "lld"), ("Competitive Programming", "leetcode", "codeforces"),
    ("Discrete Mathematics",), ("Compilers",), ("Event-Driven Architecture", "event sourcing", "cqrs"), ("Software Architecture",),
])
add("business", [
    ("Requirements Gathering", "requirement analysis", "requirements elicitation"), ("Business Analysis", "ba"),
    ("Stakeholder Management", "stakeholder communication"), ("Process Mapping", "bpmn", "process modeling"),
    ("User Stories", "acceptance criteria"), ("Agile", "agile methodology"), ("Scrum",), ("Kanban",),
    ("Product Management", "product thinking"), ("Market Research",), ("Financial Analysis", "financial modeling"),
    ("Gap Analysis",), ("UML", "use case diagrams", "sequence diagrams"), ("Wireframing", "mockups", "prototyping"),
    ("Business Intelligence", "bi"), ("CRM", "salesforce"), ("SAP",), ("Project Management", "pmp"),
    ("Documentation", "technical writing", "brd", "frd"), ("Domain Knowledge",), ("Data-Driven Decision Making",),
    ("Root Cause Analysis", "rca", "5 whys"), ("SWOT Analysis",), ("Cost-Benefit Analysis",), ("UX Research", "user research"),
    ("UI/UX Design", "ux design", "ui design", "user experience"), ("Digital Marketing", "seo"),
])
add("soft-skills", [
    ("Communication", "communication skills", "verbal communication", "written communication"), ("Teamwork", "collaboration", "team player"),
    ("Problem Solving", "problem-solving", "analytical thinking"), ("Critical Thinking",), ("Leadership", "team leadership"),
    ("Time Management", "prioritization"), ("Adaptability", "flexibility"), ("Presentation Skills", "public speaking", "presentations"),
    ("Mentoring", "coaching"), ("Attention to Detail",), ("Creativity",), ("Negotiation",), ("Conflict Resolution",),
    ("Emotional Intelligence",), ("Self-Learning", "self-motivated", "continuous learning", "quick learner"), ("Ownership", "accountability"),
    ("Customer Focus", "client handling", "customer service"), ("Decision Making",), ("Storytelling",), ("Interpersonal Skills",),
])
