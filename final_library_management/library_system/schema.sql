-- ============================================================
--  Final Library Management System
--  Database: final_library_management
--  Roles: student | faculty | librarian (faculty with is_librarian=1)
--  Run: mysql -u root -p < schema.sql
-- ============================================================

CREATE DATABASE IF NOT EXISTS final_library_management;
USE final_library_management;

-- ── Students ─────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS students (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    name        VARCHAR(120)    NOT NULL,
    email       VARCHAR(180)    UNIQUE NOT NULL,
    student_id  VARCHAR(40)     UNIQUE NOT NULL,
    password    VARCHAR(255)    NOT NULL,
    program     VARCHAR(120),
    year        VARCHAR(30),
    phone       VARCHAR(30),
    created_at  DATETIME        DEFAULT CURRENT_TIMESTAMP
);

-- ── Faculty (includes Librarian when is_librarian=1) ─────────
CREATE TABLE IF NOT EXISTS faculty (
    id              INT AUTO_INCREMENT PRIMARY KEY,
    name            VARCHAR(120)    NOT NULL,
    email           VARCHAR(180)    UNIQUE NOT NULL,
    employee_id     VARCHAR(40)     UNIQUE NOT NULL,
    password        VARCHAR(255)    NOT NULL,
    department      VARCHAR(120),
    designation     VARCHAR(80),
    phone           VARCHAR(30),
    office          VARCHAR(80),
    specialization  VARCHAR(180),
    is_librarian    TINYINT(1)      DEFAULT 0,
    created_at      DATETIME        DEFAULT CURRENT_TIMESTAMP
);

-- ── Courses ───────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS courses (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    code        VARCHAR(20)     NOT NULL,
    name        VARCHAR(180)    NOT NULL,
    credits     INT             DEFAULT 3,
    department  VARCHAR(120)
);

-- ── Enrolments ────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS enrolments (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    student_id  INT             NOT NULL,
    course_id   INT             NOT NULL,
    grade       VARCHAR(5),
    status      ENUM('Enrolled','Completed','In Progress') DEFAULT 'Enrolled',
    FOREIGN KEY (student_id) REFERENCES students(id)  ON DELETE CASCADE,
    FOREIGN KEY (course_id)  REFERENCES courses(id)   ON DELETE CASCADE
);

-- ── Books ─────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS books (
    book_id     INT AUTO_INCREMENT PRIMARY KEY,
    title       VARCHAR(255)    NOT NULL,
    author      VARCHAR(180)    NOT NULL,
    category    VARCHAR(100),
    isbn        VARCHAR(20)     UNIQUE,
    publisher   VARCHAR(180),
    year        INT,
    quantity    INT             DEFAULT 1,
    available   INT             DEFAULT 1,
    created_at  DATETIME        DEFAULT CURRENT_TIMESTAMP
);

-- ── Library Members (managed by librarian) ───────────────────
CREATE TABLE IF NOT EXISTS members (
    member_id   INT AUTO_INCREMENT PRIMARY KEY,
    name        VARCHAR(120)    NOT NULL,
    email       VARCHAR(180)    UNIQUE NOT NULL,
    phone       VARCHAR(30),
    address     TEXT,
    created_at  DATETIME        DEFAULT CURRENT_TIMESTAMP
);

-- ── Borrow Requests ───────────────────────────────────────────
CREATE TABLE IF NOT EXISTS borrow_requests (
    request_id      INT AUTO_INCREMENT PRIMARY KEY,
    requester_id    INT             NOT NULL,
    requester_type  ENUM('student','faculty') NOT NULL,
    book_id         INT             NOT NULL,
    request_date    DATE            NOT NULL,
    due_date        DATE,
    status          ENUM('Pending','Approved','Rejected','Returned') DEFAULT 'Pending',
    handled_by      INT,
    handled_at      DATETIME,
    return_date     DATETIME,
    notes           VARCHAR(255),
    FOREIGN KEY (book_id) REFERENCES books(book_id) ON DELETE CASCADE
);

-- ── Sample Courses ────────────────────────────────────────────
INSERT IGNORE INTO courses (code, name, credits, department) VALUES
  ('CS301',   'Data Structures & Algorithms', 3, 'Computer Science'),
  ('CS302',   'Database Systems',             3, 'Computer Science'),
  ('CS401',   'Machine Learning',             4, 'Computer Science'),
  ('MATH201', 'Linear Algebra',               3, 'Mathematics'),
  ('CS450',   'Capstone Project',             6, 'Computer Science');

-- ── Sample Books ──────────────────────────────────────────────
INSERT IGNORE INTO books (title, author, category, isbn, publisher, year, quantity, available) VALUES
  ('Data Structures & Algorithms', 'Thomas Cormen',        'Computer Science', '978-0262033848', 'MIT Press',      2022, 5, 5),
  ('Clean Code',                   'Robert C. Martin',     'Software Eng.',    '978-0132350884', 'Prentice Hall',  2008, 3, 3),
  ('Database System Concepts',     'Silberschatz',         'Databases',        '978-0078022159', 'McGraw-Hill',    2019, 4, 4),
  ('Artificial Intelligence',      'Stuart Russell',       'AI & ML',          '978-0136042594', 'Pearson',        2020, 2, 2),
  ('Computer Networks',            'Andrew Tanenbaum',     'Networking',       '978-0132126953', 'Prentice Hall',  2021, 3, 3),
  ('Introduction to Python',       'Mark Lutz',            'Programming',      '978-1449355739', "O'Reilly",       2013, 6, 6),
  ('The Pragmatic Programmer',     'David Thomas',         'Software Eng.',    '978-0135957059', 'Addison-Wesley', 2019, 2, 2);
