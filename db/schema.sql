CREATE DATABASE IF NOT EXISTS sis;
USE sis;
CREATE TABLE students (id INT PRIMARY KEY, name VARCHAR(100));
CREATE TABLE courses (id INT PRIMARY KEY, name VARCHAR(100), seats INT);
CREATE TABLE enrollments (
  id INT AUTO_INCREMENT PRIMARY KEY,
  student_id INT, course_id INT,
  UNIQUE (student_id, course_id),
  FOREIGN KEY (student_id) REFERENCES students(id),
  FOREIGN KEY (course_id) REFERENCES courses(id));
INSERT INTO students VALUES (221006711,'Youssef'),(221006326,'Mazen'),(221004116,'Mohamed');
INSERT INTO courses VALUES (4307,'Cloud Computing',30),(4308,'Digital Forensics',2);
