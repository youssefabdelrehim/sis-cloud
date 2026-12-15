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
CREATE TABLE grades (
  student_id INT, course_id INT, credits INT, grade_points DECIMAL(3,2),
  PRIMARY KEY (student_id, course_id),
  FOREIGN KEY (student_id) REFERENCES students(id),
  FOREIGN KEY (course_id) REFERENCES courses(id));
INSERT INTO students VALUES (221006711,'Youssef'),(221006326,'Mazen'),(221004116,'Mohamed');
INSERT INTO courses VALUES (4307,'Cloud Computing',30),(4308,'Digital Forensics',2),
  (4201,'Computer Networks',40),(4202,'Operating Systems',40);
INSERT INTO grades VALUES (221006711,4201,3,3.70),(221006711,4202,3,4.00),
  (221006326,4201,3,3.30),(221006326,4202,3,3.70),
  (221004116,4201,3,4.00),(221004116,4202,3,3.00);
