"""Static learning task templates per skill."""

TASK_TEMPLATES: dict[str, list[dict]] = {
    "Java": [
        {
            "title": "Core Java Syntax, Types & Control Flow",
            "description": "Review primitives, wrapper classes, immutability of Strings, StringBuilder, and control statements.",
            "learning_objectives": "Write clean, type-safe Java code and avoid common String concatenation pitfalls.",
            "estimated_hours": 6,
            "resource_url": "https://dev.java/learn/",
        },
        {
            "title": "Collections Framework & Generics",
            "description": "Master ArrayList, LinkedList, HashMap, HashSet, TreeMap, Comparable vs Comparator, and internal hashing.",
            "learning_objectives": "Choose optimal collections based on time complexity and ordering guarantees.",
            "estimated_hours": 8,
            "resource_url": "https://dev.java/learn/api/collections-framework/",
        },
        {
            "title": "Exception Handling & Streams API",
            "description": "Practice checked vs unchecked exceptions, try-with-resources, lambdas, map/filter/reduce pipelines.",
            "learning_objectives": "Write declarative data transformations and handle runtime errors safely.",
            "estimated_hours": 6,
            "resource_url": "https://dev.java/learn/api/streams/",
        },
    ],
    "OOP": [
        {
            "title": "Four Pillars & SOLID Design Principles",
            "description": "Deep-dive into encapsulation, inheritance, polymorphism, abstraction, and SOLID refactoring exercises.",
            "learning_objectives": "Explain OOP trade-offs clearly in interviews with real class examples.",
            "estimated_hours": 6,
            "resource_url": "https://refactoring.guru/design-patterns",
        },
        {
            "title": "Interfaces, Abstract Classes & Design Patterns",
            "description": "Compare composition vs inheritance and implement Singleton, Factory, Strategy, and Observer patterns.",
            "learning_objectives": "Model extensible software components without rigid inheritance hierarchies.",
            "estimated_hours": 6,
            "resource_url": "https://refactoring.guru/design-patterns/catalog",
        },
    ],
    "DSA": [
        {
            "title": "Arrays, Two Pointers & Sliding Window",
            "description": "Solve 15 progressive problems covering prefix sums, Kadane's algorithm, and variable sliding windows.",
            "learning_objectives": "Recognize O(n) linear patterns and reduce brute-force O(n^2) solutions.",
            "estimated_hours": 12,
            "resource_url": "https://visualgo.net/en",
        },
        {
            "title": "Hashing, Stacks, Queues & Linked Lists",
            "description": "Practice monotonic stacks, LRU cache concepts, fast/slow pointer cycle detection, and reversal patterns.",
            "learning_objectives": "Analyze memory vs speed trade-offs and trace pointer mutations accurately.",
            "estimated_hours": 10,
            "resource_url": "https://visualgo.net/en/list",
        },
        {
            "title": "Trees, Graphs, BFS/DFS & Sorting",
            "description": "Implement BST traversals, binary search variants, topological sort, and shortest path basics.",
            "learning_objectives": "Solve interview-grade recursion and graph traversal problems with confidence.",
            "estimated_hours": 14,
            "resource_url": "https://visualgo.net/en/graphds",
        },
    ],
    "Spring Boot": [
        {
            "title": "Dependency Injection, Beans & Configuration",
            "description": "Understand Spring IoC container, annotations, application profiles, and auto-configuration lifecycle.",
            "learning_objectives": "Bootstrap a clean layered Spring Boot service with constructor injection.",
            "estimated_hours": 8,
            "resource_url": "https://spring.io/guides",
        },
        {
            "title": "REST Controllers, Validation & Spring Data JPA",
            "description": "Build CRUD endpoints with DTO validation, global exception handlers, and JPA entity relationships.",
            "learning_objectives": "Ship a production-style backend API with clean error contracts and pagination.",
            "estimated_hours": 12,
            "resource_url": "https://spring.io/guides/tutorials/rest",
        },
    ],
    "SQL and DBMS": [
        {
            "title": "Relational Joins, Subqueries & Aggregations",
            "description": "Practice INNER/LEFT joins, GROUP BY/HAVING, window functions, and query readability exercises.",
            "learning_objectives": "Write accurate analytical and reporting SQL queries without duplicate fan-out.",
            "estimated_hours": 8,
            "resource_url": "https://www.postgresql.org/docs/current/tutorial-sql.html",
        },
        {
            "title": "Normalization, Indexing & ACID Transactions",
            "description": "Study 1NF-BCNF, B-Tree indexes, EXPLAIN plans, isolation levels, and deadlock prevention.",
            "learning_objectives": "Design normalized schemas and diagnose slow queries during interviews.",
            "estimated_hours": 8,
            "resource_url": "https://use-the-index-luke.com/",
        },
    ],
    "REST API": [
        {
            "title": "HTTP Semantics, Status Codes & API Contracts",
            "description": "Master idempotency, RESTful resource naming, filtering, pagination, and versioning conventions.",
            "learning_objectives": "Design predictable REST APIs with proper 2xx/4xx/5xx status codes.",
            "estimated_hours": 6,
            "resource_url": "https://developer.mozilla.org/en-US/docs/Web/HTTP/Status",
        },
        {
            "title": "Authentication, Security & Documentation",
            "description": "Review session cookies vs tokens, CORS, rate limiting, input validation, and OpenAPI specs.",
            "learning_objectives": "Secure endpoints against common web vulnerabilities and test collections cleanly.",
            "estimated_hours": 8,
            "resource_url": "https://owasp.org/www-project-api-security/",
        },
    ],
    "Aptitude": [
        {
            "title": "Quantitative Aptitude Foundations",
            "description": "Timed drills on percentages, profit/loss, ratios, time-speed-distance, and permutations.",
            "learning_objectives": "Improve calculation speed and accuracy under placement test pressure.",
            "estimated_hours": 8,
            "resource_url": "https://www.khanacademy.org/math",
        },
        {
            "title": "Logical Reasoning & Verbal Comprehension",
            "description": "Practice seating arrangements, syllogisms, data interpretation, and reading comprehension sets.",
            "learning_objectives": "Eliminate distractor options quickly and maintain 75%+ accuracy.",
            "estimated_hours": 6,
            "resource_url": "https://www.khanacademy.org/test-prep",
        },
    ],
}


def get_templates_for_skill(skill_name: str, is_strong_advanced: bool = False) -> list[dict]:
    if is_strong_advanced:
        return [
            {
                "title": f"Advanced {skill_name} Practice & Edge Cases",
                "description": f"Consolidate mastery of {skill_name} with timed scenario drills and trade-off discussions.",
                "learning_objectives": f"Articulate advanced {skill_name} decisions clearly in technical interviews.",
                "estimated_hours": 4,
                "resource_url": "",
            }
        ]
    if skill_name in TASK_TEMPLATES:
        return TASK_TEMPLATES[skill_name]
    lower = skill_name.lower()
    if "sql" in lower:
        return TASK_TEMPLATES["SQL and DBMS"]
    if "collection" in lower:
        return TASK_TEMPLATES["Java"][1:2]
    return [
        {
            "title": f"{skill_name} Core Concepts & Syntax",
            "description": f"Review foundational principles, common idioms, and core workflows in {skill_name}.",
            "learning_objectives": f"Build reliable working knowledge of {skill_name} essentials.",
            "estimated_hours": 6,
            "resource_url": "",
        },
        {
            "title": f"{skill_name} Applied Practice Mini-Project",
            "description": f"Complete a focused hands-on exercise applying {skill_name} to a realistic task.",
            "learning_objectives": f"Demonstrate {skill_name} competency with verifiable output.",
            "estimated_hours": 8,
            "resource_url": "",
        },
    ]
