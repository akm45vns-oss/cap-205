"""
Structured sample educational content for Phase 3 seeding:
3 Courses, 9 Topics, 135 MCQs (15 per topic: 5 easy, 5 medium, 5 hard).
Each question tuple/dict has:
- question_text
- difficulty ('easy' | 'medium' | 'hard')
- options (list of 4 strings)
- correct_index (0..3)
- explanation
"""


def q(text: str, difficulty: str, options: list[str], correct_index: int, explanation: str) -> dict:
    assert len(options) == 4, f"Expected 4 options for: {text}"
    assert 0 <= correct_index < 4, f"Invalid correct_index for: {text}"
    return {
        "question_text": text,
        "difficulty": difficulty,
        "options": options,
        "correct_index": correct_index,
        "explanation": explanation,
    }


SAMPLE_COURSES = [
    {
        "title": "Python Programming",
        "description": "Core Python syntax, data types, control flow, and modular functions for BCA learners.",
        "topics": [
            {
                "title": "Variables and Data Types",
                "description": "Python variables, dynamic typing, primitive types, lists, tuples, sets, and dictionaries.",
                "questions": [
                    q("Which data type is used in Python to store whole numbers without a decimal point?", "easy", ["float", "int", "str", "bool"], 1, "The int type represents integers (whole numbers) of arbitrary precision in Python."),
                    q("What is the output of type(3.14) in Python?", "easy", ["<class 'int'>", "<class 'decimal'>", "<class 'float'>", "<class 'number'>"], 2, "Numbers with a decimal point are stored as floating-point values (<class 'float'>)."),
                    q("Which of the following is a valid Python variable name?", "easy", ["2nd_value", "student-name", "student_name", "class"], 2, "Variable names may contain letters, digits, and underscores, cannot start with a digit, and cannot be keywords."),
                    q("Which literal represents a Boolean value in Python?", "easy", ["true", "True", "TRUE", "'True'"], 1, "Python Boolean literals are capitalized as True and False."),
                    q("Which brackets are used to create a Python list?", "easy", ["()", "{}", "[]", "<>"], 2, "Square brackets [] define a mutable list in Python."),
                    q("What is the key difference between a list and a tuple in Python?", "medium", ["Lists store only numbers; tuples store strings", "Lists are mutable; tuples are immutable", "Tuples allow duplicate values; lists do not", "Lists are faster than tuples in all cases"], 1, "Lists can be modified after creation (mutable), whereas tuples cannot be changed (immutable)."),
                    q("What will len({'a': 1, 'b': 2, 'a': 3}) return?", "medium", ["3", "2", "1", "Error"], 1, "Dictionary keys must be unique; the second 'a' overwrites the first, leaving 2 keys."),
                    q("What is the result of bool([]) in Python?", "medium", ["True", "False", "None", "TypeError"], 1, "Empty sequences such as [] or '' evaluate to False in a Boolean context."),
                    q("What does the expression '5' + '3' evaluate to in Python?", "medium", ["8", "'53'", "TypeError", "15"], 1, "The + operator concatenates strings, producing '53'."),
                    q("Which built-in function converts the string '42' into an integer?", "medium", ["str('42')", "float('42')", "int('42')", "ord('42')"], 2, "int('42') parses a numeric string into the integer 42."),
                    q("What is the output of: a = [1, 2]; b = a; b.append(3); print(a)?", "hard", ["[1, 2]", "[1, 2, 3]", "[3]", "TypeError"], 1, "b = a copies the reference to the same list object, so mutating b also mutates a."),
                    q("Which statement about Python sets is true?", "hard", ["Sets preserve insertion order and allow duplicates", "Sets are mutable, unordered collections of unique hashable elements", "Sets can contain lists as elements", "Sets are indexed using integers like s[0]"], 1, "Sets store unique hashable elements and do not support integer indexing."),
                    q("What is the result of 10 / 2 and 10 // 2 in Python 3?", "hard", ["5 and 5", "5.0 and 5", "5 and 5.0", "5.0 and 5.0"], 1, "True division (/) always returns a float (5.0), while floor division (//) on ints returns an int (5)."),
                    q("What happens when you try to use a list as a dictionary key in Python?", "hard", ["It works if the list is empty", "Python converts it to a tuple automatically", "It raises TypeError: unhashable type: 'list'", "It raises KeyError"], 2, "Dictionary keys must be hashable; mutable lists are unhashable and raise TypeError."),
                    q("What is the value of x after: x = (5) vs y = (5,)?", "hard", ["Both are tuples", "x is an int and y is a 1-element tuple", "x is a tuple and y is a syntax error", "Both are ints"], 1, "Parentheses around a single value (5) are grouping; a trailing comma (5,) creates a 1-element tuple."),
                ],
            },
            {
                "title": "Loops and Conditional Statements",
                "description": "Control flow using if/elif/else, for/while loops, break, continue, and range().",
                "questions": [
                    q("Which keyword is used for an alternative condition after an 'if' statement in Python?", "easy", ["elseif", "else if", "elif", "when"], 2, "Python uses elif as the contraction for 'else if'."),
                    q("Which statement immediately exits the nearest enclosing loop?", "easy", ["stop", "exit", "break", "continue"], 2, "The break statement terminates the current loop immediately."),
                    q("What does range(5) generate when iterated over?", "easy", ["1, 2, 3, 4, 5", "0, 1, 2, 3, 4", "0, 1, 2, 3, 4, 5", "1, 2, 3, 4"], 1, "range(5) starts at 0 by default and stops before 5."),
                    q("Which statement skips the rest of the current loop iteration and moves to the next one?", "easy", ["pass", "skip", "break", "continue"], 3, "continue jumps directly to the next iteration of the loop."),
                    q("What is the purpose of the 'pass' statement in Python?", "easy", ["To exit a program", "To act as a null placeholder where syntax requires a statement", "To skip a loop iteration", "To raise an exception"], 1, "pass is a no-op placeholder used when a block is syntactically required but empty."),
                    q("How many times does the loop 'for i in range(2, 10, 3):' execute?", "medium", ["2", "3", "4", "8"], 1, "range(2, 10, 3) yields 2, 5, 8 — a total of 3 iterations."),
                    q("When does the 'else' block attached to a Python 'for' loop execute?", "medium", ["Only if the loop raises an exception", "Only when the loop finishes normally without hitting 'break'", "Only if the loop executes zero times", "Every time after each iteration"], 1, "A loop's else clause runs when the loop exhausts its iterable without executing break."),
                    q("What is the output of: x = 5; print('A' if x > 3 else 'B')?", "medium", ["A", "B", "True", "SyntaxError"], 0, "The conditional expression evaluates x > 3 (True) and returns 'A'."),
                    q("Which loop is best suited when the number of iterations depends on a runtime condition rather than a fixed sequence?", "medium", ["for loop", "while loop", "range loop", "switch loop"], 1, "A while loop repeats as long as a Boolean condition remains True."),
                    q("What does enumerate(['a', 'b']) yield in each iteration?", "medium", ["Only the element", "Only the index", "A tuple of (index, element)", "A dictionary"], 2, "enumerate() pairs each index (starting at 0) with its corresponding item."),
                    q("What is the output of: total = 0; for i in range(1, 5): if i % 2 == 0: total += i; print(total)?", "hard", ["4", "6", "10", "2"], 1, "The even numbers in 1..4 are 2 and 4, so total = 2 + 4 = 6."),
                    q("In a nested loop, what does 'break' inside the inner loop do?", "hard", ["Exits both inner and outer loops", "Exits only the inner loop", "Restarts the outer loop", "Terminates the function"], 1, "break only exits the innermost loop that contains it."),
                    q("What happens if a 'while True:' loop has no 'break' or 'return' inside it?", "hard", ["Python stops it after 1000 iterations", "It raises a LoopError", "It creates an infinite loop", "It runs once and exits"], 2, "Without a termination path, while True runs indefinitely."),
                    q("What is the result of: [x for x in range(5) if x % 2 == 1]?", "hard", ["[0, 2, 4]", "[1, 3]", "[1, 3, 5]", "[0, 1, 2, 3, 4]"], 1, "Only odd numbers in 0..4 (1 and 3) satisfy x % 2 == 1."),
                    q("Why can 'and' and 'or' be described as short-circuit operators in Python?", "hard", ["They only work on integers", "They stop evaluating as soon as the final truth value is determined", "They execute in parallel", "They convert all operands to strings"], 1, "In 'A and B', if A is falsy B is not evaluated; in 'A or B', if A is truthy B is not evaluated."),
                ],
            },
            {
                "title": "Functions",
                "description": "Defining functions, parameters, return values, scope, default arguments, and *args/**kwargs.",
                "questions": [
                    q("Which keyword is used to define a function in Python?", "easy", ["function", "func", "def", "define"], 2, "Functions in Python are defined using the def keyword."),
                    q("What does a Python function return if it has no 'return' statement?", "easy", ["0", "False", "None", "Empty string"], 2, "Functions without an explicit return statement implicitly return None."),
                    q("Which keyword sends a value back from a function to its caller?", "easy", ["output", "send", "return", "yield_back"], 2, "The return statement exits the function and passes a value back to the caller."),
                    q("What is a parameter in a function definition?", "easy", ["The value returned by the function", "A variable listed inside the parentheses of def", "A global variable", "A loop counter"], 1, "Parameters are the named placeholders in a function's definition."),
                    q("What is a docstring in a Python function?", "easy", ["A syntax error", "A string literal placed as the first statement to document the function", "A hidden return value", "A type of loop"], 1, "A docstring describes what the function does and is stored in __doc__."),
                    q("What is the purpose of default parameter values like def greet(name='Guest'):?", "medium", ["To make the parameter read-only", "To provide a fallback value when the caller omits that argument", "To force keyword-only calls", "To convert the argument to a string"], 1, "Default arguments are used when no value is passed for that parameter."),
                    q("What does *args allow a Python function to accept?", "medium", ["Only keyword arguments", "A variable number of positional arguments as a tuple", "Only two arguments", "A dictionary of types"], 1, "*args collects extra positional arguments into a tuple."),
                    q("What does **kwargs collect inside a function?", "medium", ["Positional arguments as a list", "Keyword arguments as a dictionary", "Global variables", "Return values"], 1, "**kwargs collects extra keyword arguments into a dictionary."),
                    q("What is a lambda function in Python?", "medium", ["A function with no parameters", "An anonymous single-expression function", "A recursive function", "A class constructor"], 1, "lambda creates a small anonymous function limited to a single expression."),
                    q("Where is a local variable defined inside a function accessible?", "medium", ["Throughout the entire program", "Only inside that function's scope", "Only in other modules", "Only inside loops"], 1, "Local variables exist only within the function where they are assigned."),
                    q("Why is using a mutable default argument like def add_item(lst=[]): risky in Python?", "hard", ["Lists cannot be passed to functions", "The default list is created once at function definition and shared across calls", "It raises SyntaxError", "It slows down the CPU"], 1, "Default argument objects are evaluated once at def time, so mutating lst persists across calls."),
                    q("What does the 'global' keyword inside a function allow?", "hard", ["Creating a new local variable", "Modifying a variable defined at the module (global) level", "Sharing variables across separate computers", "Preventing recursion"], 1, "Declaring 'global x' lets assignments inside the function rebind the module-level variable x."),
                    q("What is recursion in Python?", "hard", ["A loop inside a function", "A function calling itself with a base case to terminate", "Importing a module twice", "Using multiple return statements"], 1, "A recursive function solves a problem by calling itself on smaller inputs until reaching a base case."),
                    q("What happens if positional arguments follow keyword arguments in a function call like f(a=1, 2)?", "hard", ["Python reorders them automatically", "It raises a SyntaxError", "2 is ignored", "a becomes 2"], 1, "In Python, positional arguments must always appear before keyword arguments."),
                    q("What does a higher-order function do?", "hard", ["Runs faster than normal functions", "Takes one or more functions as arguments or returns a function", "Uses only global variables", "Cannot have parameters"], 1, "Functions like map() and filter() are higher-order because they accept functions as arguments."),
                ],
            },
        ],
    },
    {
        "title": "Database Management System",
        "description": "Relational database concepts, SQL queries, joins, and schema normalisation.",
        "topics": [
            {
                "title": "SQL Fundamentals",
                "description": "DDL, DML, SELECT queries, filtering with WHERE, sorting, and aggregate functions.",
                "questions": [
                    q("Which SQL command is used to retrieve data from a table?", "easy", ["GET", "FETCH", "SELECT", "READ"], 2, "SELECT queries and retrieves rows from database tables."),
                    q("Which SQL clause filters rows based on a condition?", "easy", ["ORDER BY", "WHERE", "GROUP BY", "FROM"], 1, "The WHERE clause filters rows before grouping or output."),
                    q("Which SQL statement adds new rows to a table?", "easy", ["ADD INTO", "INSERT INTO", "UPDATE", "CREATE ROW"], 1, "INSERT INTO inserts new records into a table."),
                    q("What does the SQL keyword DISTINCT do in a SELECT query?", "easy", ["Sorts the results", "Removes duplicate rows from the output", "Deletes duplicate rows from the table", "Counts rows"], 1, "SELECT DISTINCT returns only unique values in the result set."),
                    q("Which SQL statement removes an entire table and its data from the database?", "easy", ["DELETE TABLE", "REMOVE TABLE", "DROP TABLE", "TRUNCATE ROW"], 2, "DROP TABLE permanently deletes the table structure and its data."),
                    q("What is the difference between WHERE and HAVING in SQL?", "medium", ["There is no difference", "WHERE filters individual rows before grouping; HAVING filters groups after GROUP BY", "HAVING is faster than WHERE", "WHERE only works with numbers"], 1, "WHERE filters rows prior to aggregation, whereas HAVING filters aggregated groups."),
                    q("Which aggregate function counts the number of rows in a result set?", "medium", ["SUM()", "TOTAL()", "COUNT()", "LEN()"], 2, "COUNT() returns the number of rows or non-NULL values."),
                    q("What does UPDATE students SET grade = 'A'; without a WHERE clause do?", "medium", ["Updates only the first row", "Updates the grade column for every row in the table", "Raises a syntax error", "Does nothing"], 1, "Omitting WHERE in an UPDATE statement applies the change to all rows."),
                    q("Which constraint ensures that every value in a column is unique and not NULL?", "medium", ["CHECK", "DEFAULT", "PRIMARY KEY", "INDEX"], 2, "A PRIMARY KEY uniquely identifies each row and cannot contain NULL."),
                    q("Which SQL clause sorts query results in descending order?", "medium", ["SORT BY col DESC", "ORDER BY col DESC", "GROUP BY col DESC", "ARRANGE BY col DESC"], 1, "ORDER BY column_name DESC sorts results from highest to lowest."),
                    q("What is the difference between DELETE FROM t and TRUNCATE TABLE t?", "hard", ["DELETE removes the table; TRUNCATE does not", "DELETE can use WHERE and logs row deletions; TRUNCATE quickly removes all rows", "TRUNCATE can use WHERE", "They are identical in all databases"], 1, "DELETE supports WHERE filtering per row, whereas TRUNCATE removes all rows at once."),
                    q("In SQL, what does the expression NULL = NULL evaluate to?", "hard", ["True", "False", "UNKNOWN (neither true nor false)", "0"], 2, "NULL represents an unknown value; you must use IS NULL or IS NOT NULL."),
                    q("Which wildcard in SQL LIKE matches zero or more characters?", "hard", ["?", "*", "%", "_"], 2, "% matches any sequence of zero or more characters, while _ matches a single character."),
                    q("What is the purpose of a FOREIGN KEY constraint?", "hard", ["To encrypt a column", "To enforce referential integrity between two tables", "To sort rows automatically", "To allow duplicate primary keys"], 1, "A foreign key ensures values match a primary/unique key in the referenced table."),
                    q("In what logical order does SQL process a SELECT query?", "hard", ["SELECT -> FROM -> WHERE", "FROM -> WHERE -> GROUP BY -> HAVING -> SELECT -> ORDER BY", "WHERE -> FROM -> SELECT -> ORDER BY", "ORDER BY -> SELECT -> FROM"], 1, "Logically, SQL evaluates FROM and WHERE before grouping, SELECT projection, and ORDER BY."),
                ],
            },
            {
                "title": "SQL Joins",
                "description": "Combining relational tables with INNER JOIN, LEFT JOIN, RIGHT JOIN, FULL JOIN, and self-joins.",
                "questions": [
                    q("Which join returns only the rows that have matching values in both tables?", "easy", ["LEFT JOIN", "INNER JOIN", "CROSS JOIN", "FULL OUTER JOIN"], 1, "INNER JOIN returns only rows where the join condition matches in both tables."),
                    q("Which join returns all rows from the left table and matching rows from the right table?", "easy", ["INNER JOIN", "RIGHT JOIN", "LEFT JOIN", "SELF JOIN"], 2, "LEFT JOIN (LEFT OUTER JOIN) preserves all rows from the left table."),
                    q("What value appears in right-table columns when a LEFT JOIN finds no match?", "easy", ["0", "Empty string", "NULL", "False"], 2, "Unmatched columns from the right table are filled with NULL."),
                    q("Which keyword specifies the join condition between two tables?", "easy", ["WHERE ONLY", "ON", "MATCH", "LINK"], 1, "The ON clause specifies how rows from the two tables are matched."),
                    q("What is a self-join?", "easy", ["A join that requires no ON clause", "A table joined to itself using aliases", "A join between three databases", "An automatic primary key"], 1, "A self-join joins a table to itself (e.g., employees and their managers) using table aliases."),
                    q("What does a CROSS JOIN produce between a table with 4 rows and a table with 5 rows?", "medium", ["4 rows", "5 rows", "9 rows", "20 rows"], 3, "CROSS JOIN produces the Cartesian product: 4 x 5 = 20 rows."),
                    q("When joining two tables that both have a column named 'id', how do you avoid ambiguity?", "medium", ["Rename the database", "Qualify the column with table name or alias (e.g., u.id)", "Use SELECT *", "Drop one column"], 1, "Prefixing columns with table aliases (e.g., users.id or u.id) resolves ambiguity."),
                    q("Which join returns all rows from both tables, placing NULLs where matches do not exist?", "medium", ["INNER JOIN", "LEFT JOIN", "FULL OUTER JOIN", "NATURAL JOIN"], 2, "FULL OUTER JOIN combines the results of both LEFT and RIGHT outer joins."),
                    q("What happens if you put a filter on the right table's column in the WHERE clause after a LEFT JOIN (e.g., WHERE r.status = 'active')?", "medium", ["It keeps all unmatched left rows", "It filters out unmatched left rows because r.status is NULL, turning it into an INNER JOIN", "It raises a syntax error", "It duplicates rows"], 1, "Filtering non-NULL values on the right table in WHERE discards rows where the right side was NULL."),
                    q("Which clause is shorthand when both tables share the exact same join column name?", "medium", ["ON SAME", "USING (column_name)", "MATCH (column_name)", "WITH (column_name)"], 1, "JOIN ... USING (col) matches rows on a identically named column in both tables."),
                    q("How can you find rows in Table A that have NO matching row in Table B using a join?", "hard", ["INNER JOIN B ON A.id = B.a_id", "LEFT JOIN B ON A.id = B.a_id WHERE B.a_id IS NULL", "CROSS JOIN B", "RIGHT JOIN B WHERE A.id IS NULL"], 1, "An anti-join pattern uses LEFT JOIN followed by WHERE B.key IS NULL."),
                    q("Why is a NATURAL JOIN often avoided in production SQL?", "hard", ["It is slower than CROSS JOIN", "It implicitly joins on all columns with matching names, which can break if schemas change", "It only works on 2-column tables", "It deletes duplicate columns"], 1, "NATURAL JOIN silently matches any identically named columns, creating fragile queries."),
                    q("If Table A has 3 rows with key=1 and Table B has 2 rows with key=1, how many rows does A INNER JOIN B ON A.key = B.key return?", "hard", ["2", "3", "5", "6"], 3, "Each of the 3 rows in A matches each of the 2 rows in B, yielding 3 x 2 = 6 rows."),
                    q("What is an equi-join?", "hard", ["A join using the = comparison operator", "A join between tables with equal row counts", "A join without foreign keys", "A join that returns equal numbers of NULLs"], 0, "An equi-join uses equality (=) in the join condition."),
                    q("In SQLite, which outer join type was historically unsupported before version 3.39.0, often requiring UNION of two LEFT JOINs?", "hard", ["INNER JOIN", "LEFT JOIN", "RIGHT and FULL OUTER JOIN", "CROSS JOIN"], 2, "Older SQLite versions lacked RIGHT/FULL OUTER JOIN; modern SQLite (3.39+) supports them."),
                ],
            },
            {
                "title": "Normalisation",
                "description": "Database anomalies, functional dependencies, 1NF, 2NF, 3NF, and BCNF.",
                "questions": [
                    q("What is the main goal of database normalisation?", "easy", ["To increase data redundancy", "To reduce data redundancy and prevent update anomalies", "To slow down queries", "To remove all primary keys"], 1, "Normalisation organizes tables to minimize redundancy and eliminate insertion, update, and deletion anomalies."),
                    q("What does First Normal Form (1NF) require?", "easy", ["No transitive dependencies", "Atomic (indivisible) column values and no repeating groups", "At least three foreign keys", "Only numeric columns"], 1, "1NF requires each cell to hold a single atomic value with no repeating groups or arrays."),
                    q("What is a primary key?", "easy", ["Any column that allows NULL", "A minimal set of attributes that uniquely identifies each row in a table", "A duplicate index", "A text description"], 1, "A primary key uniquely identifies every record in a relation."),
                    q("Which anomaly occurs when updating one fact requires modifying multiple rows inconsistently?", "easy", ["Insertion anomaly", "Update anomaly", "Deletion anomaly", "Join anomaly"], 1, "An update anomaly happens when duplicated data is updated in some rows but not others."),
                    q("Which normal form comes immediately after 2NF?", "easy", ["1NF", "3NF", "4NF", "0NF"], 1, "The standard progression is 1NF -> 2NF -> 3NF -> BCNF."),
                    q("What does Second Normal Form (2NF) eliminate?", "medium", ["Atomic values", "Partial dependencies on a composite primary key", "All foreign keys", "Primary keys"], 1, "2NF requires 1NF and ensures every non-prime attribute depends on the entire composite primary key, not just part of it."),
                    q("If a table is in 1NF and has a single-column primary key, is it automatically in 2NF?", "medium", ["No, never", "Yes, because partial dependency requires a composite key", "Only if it has no foreign keys", "Only if it has fewer than 5 columns"], 1, "Partial dependencies can only exist when the primary key has more than one attribute."),
                    q("What does Third Normal Form (3NF) eliminate?", "medium", ["Partial dependencies", "Transitive dependencies of non-prime attributes on the primary key", "All primary keys", "All joins"], 1, "3NF requires 2NF and removes transitive dependencies (e.g., A -> B -> C where B and C are non-key)."),
                    q("What is a functional dependency X -> Y?", "medium", ["X is larger than Y", "Knowing the value of X uniquely determines the value of Y", "X and Y are in different databases", "Y must be a primary key"], 1, "X -> Y means each value of X is associated with at most one value of Y."),
                    q("What is a deletion anomaly?", "medium", ["Deleting a table by mistake", "Losing unintended unrelated information when deleting a record", "Being unable to use DELETE", "Deleting duplicate rows"], 1, "A deletion anomaly occurs when removing a row also erases the last record of another entity."),
                    q("How does Boyce-Codd Normal Form (BCNF) differ from 3NF?", "hard", ["BCNF allows partial dependencies", "BCNF requires that for every non-trivial dependency X -> Y, X must be a superkey", "BCNF is weaker than 3NF", "BCNF only applies to NoSQL databases"], 1, "BCNF is stricter than 3NF: every determinant in a non-trivial FD must be a superkey."),
                    q("Which example violates 1NF?", "hard", ["Storing phone_number as '9876543210'", "Storing multiple comma-separated phone numbers in a single 'phones' column", "Having a composite primary key", "Having a nullable middle_name"], 1, "Storing multiple values in one cell violates atomicity required by 1NF."),
                    q("In a table Enrollment(student_id, course_id, student_name), with PK (student_id, course_id), which normal form is violated?", "hard", ["1NF", "2NF (student_name depends only on student_id)", "3NF only", "None"], 1, "student_name depends on part of the composite key (student_id), violating 2NF."),
                    q("In a table Employee(emp_id, dept_id, dept_name), with PK emp_id, which normal form is violated?", "hard", ["1NF", "2NF", "3NF (transitive dependency emp_id -> dept_id -> dept_name)", "None"], 2, "dept_name depends on non-key dept_id, which depends on emp_id — a transitive dependency violating 3NF."),
                    q("Why might a database designer intentionally denormalise a specific table?", "hard", ["To violate 1NF", "To improve read query performance by reducing expensive joins when reads vastly outnumber writes", "To create update anomalies", "To remove indexes"], 1, "Controlled denormalisation trades extra storage and write care for faster analytical/read performance."),
                ],
            },
        ],
    },
    {
        "title": "Machine Learning",
        "description": "Supervised and unsupervised learning, regression, classification, and model evaluation.",
        "topics": [
            {
                "title": "Machine Learning Fundamentals",
                "description": "Supervised vs unsupervised learning, train/test splits, overfitting, underfitting, and bias-variance.",
                "questions": [
                    q("In supervised learning, what does the training dataset include?", "easy", ["Only input features", "Input features paired with known target labels", "Only target labels", "No data at all"], 1, "Supervised learning learns a mapping from input features (X) to known target labels (y)."),
                    q("Which task is an example of unsupervised learning?", "easy", ["Predicting house prices", "Clustering customers into segments without labels", "Detecting spam emails with labelled examples", "Classifying handwritten digits"], 1, "Clustering discovers patterns in unlabelled data, which is unsupervised learning."),
                    q("Why do we split a dataset into training and testing sets?", "easy", ["To double the dataset size", "To evaluate how well the model generalizes to unseen data", "To remove missing values", "To speed up data entry"], 1, "The test set measures generalization performance on data not used during training."),
                    q("What is overfitting?", "easy", ["When a model is too simple to capture patterns", "When a model memorizes training noise and performs poorly on unseen test data", "When training data is too large", "When accuracy is 0%"], 1, "Overfitting occurs when a model fits training noise rather than the underlying pattern."),
                    q("What is a feature in a machine learning dataset?", "easy", ["An individual measurable input attribute or column", "The final prediction only", "A programming bug", "The loss function"], 0, "Features (predictors) are the input variables used by a model to make predictions."),
                    q("What is underfitting?", "medium", ["When a model performs well on test data but poorly on training data", "When a model is too simple to capture the underlying trend in both training and test data", "When a model has 100% training accuracy", "When features are scaled"], 1, "Underfitting (high bias) fails to learn the pattern even on the training set."),
                    q("What is data leakage in machine learning?", "medium", ["Losing a CSV file", "Using information from the test set or future outcomes during training", "Having missing values in a column", "Using too many epochs"], 1, "Data leakage inflates evaluation metrics unrealistically by exposing test/future information during training."),
                    q("Why is feature scaling (such as StandardScaler) important for algorithms like KNN or Logistic Regression?", "medium", ["It creates new labels", "Features on larger numeric scales would otherwise dominate distance or gradient calculations", "It removes duplicate rows", "It converts text to images"], 1, "Scaling puts features on comparable ranges so large-scale features do not dominate."),
                    q("What is k-fold cross-validation used for?", "medium", ["Deleting outliers", "Obtaining a more reliable estimate of model performance across multiple train/validation splits", "Replacing the test set permanently", "Drawing scatter plots"], 1, "Cross-validation averages performance across k folds to reduce dependence on a single split."),
                    q("In the bias-variance tradeoff, high variance typically corresponds to which issue?", "medium", ["Underfitting", "Overfitting", "Missing labels", "Zero features"], 1, "High variance means the model is overly sensitive to training fluctuations (overfitting)."),
                    q("Why must scalers or encoders be fit ONLY on the training set and then applied to the test set?", "hard", ["To make code longer", "Fitting on the full dataset leaks test-set statistics (mean/std) into training", "Scikit-learn forbids fitting on test data", "It increases training accuracy"], 1, "Computing mean/std on the test set causes subtle data leakage; transform() must use training parameters."),
                    q("What does a validation set serve for compared to a test set?", "hard", ["It is used for final deployment only", "It is used to tune hyperparameters and select models without touching the final test set", "It stores raw uncleaned data", "There is no difference"], 1, "The validation set guides model/hyperparameter selection, keeping the test set untouched for final evaluation."),
                    q("What is regularization (L1/L2) used for?", "hard", ["To increase model complexity", "To penalize large weights and reduce overfitting", "To remove target labels", "To increase training time"], 1, "Regularization adds a penalty on coefficient magnitudes to discourage overly complex models."),
                    q("Which scenario is an example of target leakage?", "hard", ["Using age to predict income", "Using final exam score to predict early-semester at-risk status", "Using attendance from week 1 to predict week 4", "Using number of clicks before a cutoff date"], 1, "Final exam score occurs after the prediction point and would not be available at prediction time."),
                    q("If a dataset has 95% negative class and 5% positive class, why can accuracy alone be misleading?", "hard", ["Accuracy is always 0%", "A naive model predicting only the negative class achieves 95% accuracy while missing all positives", "Accuracy cannot be computed for binary classes", "Precision becomes 100%"], 1, "On imbalanced datasets, metrics like Recall, F1-score, and ROC-AUC are much more informative than accuracy."),
                ],
            },
            {
                "title": "Regression",
                "description": "Linear regression, MSE, RMSE, MAE, R-squared, and residual analysis.",
                "questions": [
                    q("What type of target variable does regression predict?", "easy", ["Discrete class labels", "Continuous numerical values", "Unlabelled clusters", "Boolean flags only"], 1, "Regression models predict continuous quantities such as price, temperature, or score."),
                    q("In simple linear regression y = mx + c, what does 'm' represent?", "easy", ["The y-intercept", "The slope (weight/coefficient) of feature x", "The error term", "The number of samples"], 1, "m is the slope indicating how much y changes per unit increase in x."),
                    q("In y = mx + c, what does 'c' represent?", "easy", ["The slope", "The y-intercept (bias term)", "The correlation", "The test score"], 1, "c is the predicted value of y when x is 0."),
                    q("Which metric measures the average squared difference between actual and predicted values?", "easy", ["Accuracy", "Mean Squared Error (MSE)", "F1-score", "Recall"], 1, "MSE averages the squared residuals (y - y_hat)^2."),
                    q("Why do we often report RMSE instead of MSE?", "easy", ["RMSE is always smaller than 1", "RMSE is in the same units as the target variable", "MSE cannot be computed in Python", "RMSE ignores errors"], 1, "Taking the square root of MSE brings the error metric back to the original target units."),
                    q("What does an R-squared (R^2) score of 0.85 indicate?", "medium", ["85% classification accuracy", "The model explains 85% of the variance in the target variable", "The error is 0.85", "85% of rows were dropped"], 1, "R^2 (coefficient of determination) measures the proportion of target variance explained by the model."),
                    q("How does Mean Absolute Error (MAE) differ from MSE regarding outliers?", "medium", ["MAE penalizes outliers more heavily than MSE", "MSE penalizes large errors more heavily because errors are squared", "They treat outliers identically", "MAE ignores all errors"], 1, "Squaring residuals in MSE amplifies large errors, making MSE more sensitive to outliers than MAE."),
                    q("What is a residual in regression?", "medium", ["An unused feature", "The difference between the observed actual value and the predicted value", "The slope of the line", "The intercept"], 1, "Residual = y_actual - y_predicted."),
                    q("What is multiple linear regression?", "medium", ["Running linear regression multiple times", "Predicting a continuous target using two or more input features", "Predicting multiple classes", "Using a decision tree"], 1, "Multiple linear regression models y as a linear combination of multiple features."),
                    q("What happens if you add polynomial features (like x^2, x^3) of very high degree to linear regression?", "medium", ["It guarantees better test performance", "It increases the risk of overfitting the training data", "It turns regression into clustering", "It removes the intercept"], 1, "High-degree polynomials can wiggle excessively to fit training noise (overfitting)."),
                    q("What is multicollinearity in linear regression?", "hard", ["Having multiple target columns", "High linear correlation between two or more predictor features", "Having zero correlation with the target", "Using non-numeric targets"], 1, "Multicollinearity makes individual regression coefficients unstable and harder to interpret."),
                    q("How does Ridge (L2) regression differ from Lasso (L1) regression?", "hard", ["Ridge shrinks coefficients toward zero; Lasso can shrink some coefficients to exactly zero", "Lasso cannot be used for regression", "Ridge removes all features", "They are identical"], 0, "L1 (Lasso) promotes sparsity by setting weak feature weights to zero; L2 (Ridge) shrinks weights smoothly."),
                    q("In Ordinary Least Squares (OLS), what objective is minimized?", "hard", ["Sum of absolute errors", "Sum of squared residuals", "Log-loss", "Gini impurity"], 1, "OLS finds coefficients that minimize the sum of squared differences between actual and predicted values."),
                    q("What can an R-squared value on a test set be?", "hard", ["Always between 0 and 1", "Negative if the model performs worse than predicting the constant mean", "Greater than 1", "Only 0 or 1"], 1, "On unseen test data, R^2 can be negative when predictions are worse than simply predicting y_mean."),
                    q("Which assumption is associated with linear regression residuals?", "hard", ["Residuals should be linearly dependent on x", "Residuals should have roughly constant variance (homoscedasticity) and mean zero", "Residuals must all be positive", "Residuals must equal y"], 1, "Homoscedastic, zero-mean residuals indicate the linear model captures the systematic trend."),
                ],
            },
            {
                "title": "Classification",
                "description": "Binary classification, Logistic Regression, Decision Trees/Random Forest, confusion matrix, and ROC-AUC.",
                "questions": [
                    q("What does a classification model predict?", "easy", ["Continuous prices", "Discrete categories or class labels", "SQL queries", "Database schemas"], 1, "Classification assigns inputs to discrete classes such as Pass/Fail or At-Risk/Safe."),
                    q("Despite its name, what task is Logistic Regression used for?", "easy", ["Regression only", "Classification (predicting class probabilities)", "Clustering", "Sorting"], 1, "Logistic Regression models the probability of a discrete class using the sigmoid function."),
                    q("What is the output range of the sigmoid function used in Logistic Regression?", "easy", ["0 to 100", "-1 to 1", "0 to 1", "-infinity to +infinity"], 2, "The sigmoid function maps any real number into (0, 1), interpretable as a probability."),
                    q("In a confusion matrix, what is a True Positive (TP)?", "easy", ["An actual negative predicted as positive", "An actual positive correctly predicted as positive", "An actual positive predicted as negative", "An actual negative predicted as negative"], 1, "TP means the true label is positive and the model predicted positive."),
                    q("Which ensemble algorithm combines multiple decision trees trained on bootstrapped samples?", "easy", ["Linear Regression", "K-Means", "Random Forest", "Naive Bayes"], 2, "Random Forest aggregates predictions from many decision trees to reduce variance."),
                    q("How is Precision defined?", "medium", ["TP / (TP + FN)", "TP / (TP + FP)", "(TP + TN) / Total", "TN / (TN + FP)"], 1, "Precision measures what fraction of predicted positives are actually positive: TP / (TP + FP)."),
                    q("How is Recall (Sensitivity) defined?", "medium", ["TP / (TP + FP)", "TP / (TP + FN)", "TN / (TN + FP)", "FP / (FP + TN)"], 1, "Recall measures what fraction of actual positives were correctly identified: TP / (TP + FN)."),
                    q("What is the F1-score?", "medium", ["The arithmetic mean of accuracy and loss", "The harmonic mean of Precision and Recall", "The difference between TP and FP", "The area under the precision curve"], 1, "F1 = 2 * (Precision * Recall) / (Precision + Recall), balancing both metrics."),
                    q("When identifying at-risk students, why is Recall especially important?", "medium", ["High recall means fewer at-risk students are missed (fewer False Negatives)", "High recall removes all False Positives", "Recall ignores True Positives", "Recall only measures speed"], 0, "Missing an at-risk student (False Negative) prevents early intervention, so Recall is critical."),
                    q("What does ROC-AUC measure?", "medium", ["Training runtime in seconds", "The model's ability to rank positive instances higher than negative instances across thresholds", "Mean squared error", "Number of trees in a forest"], 1, "ROC-AUC evaluates separability across all classification thresholds (0.5 = random, 1.0 = perfect)."),
                    q("What happens if you lower the classification probability threshold from 0.5 to 0.3?", "hard", ["Recall generally increases and Precision may decrease", "Recall drops to 0", "Both Precision and Recall become 1.0", "Nothing changes"], 0, "A lower threshold predicts more positives, catching more actual positives (higher Recall) at the risk of more False Positives."),
                    q("What is a False Negative (FN) in at-risk student prediction?", "hard", ["Predicting a safe student is at-risk", "Predicting an actually at-risk student is safe", "Correctly flagging an at-risk student", "Correctly identifying a safe student"], 1, "A False Negative occurs when an at-risk student is missed by the model."),
                    q("Which impurity criterion is commonly used by Decision Trees to choose splits?", "hard", ["R-squared", "Gini impurity or Entropy", "RMSE", "Euclidean distance"], 1, "Decision tree classifiers evaluate splits using Gini impurity or information gain (entropy)."),
                    q("Why does Random Forest typically overfit less than a single deep Decision Tree?", "hard", ["It uses fewer features total", "Averaging many decorrelated trees trained on bootstrap samples and feature subsets reduces variance", "It does not use labels", "It uses linear equations"], 1, "Bagging and random feature selection decorrelate trees, reducing variance without sacrificing much bias."),
                    q("What does a ROC-AUC score of 0.50 indicate for a binary classifier?", "hard", ["Perfect classification", "Performance no better than random guessing", "50% fewer features", "Zero false negatives"], 1, "An AUC of 0.5 corresponds to the diagonal random-chance baseline."),
                ],
            },
        ],
    },
]

