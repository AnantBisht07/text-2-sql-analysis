-- Circle LMS PostgreSQL Schema
-- Stores synced data from Circle.so API

CREATE SCHEMA IF NOT EXISTS circle_lms;

-- Members/Students Table
CREATE TABLE IF NOT EXISTS circle_lms.members (
    id VARCHAR(50) PRIMARY KEY,
    email VARCHAR(255) UNIQUE,
    name VARCHAR(255),
    headline VARCHAR(500),
    bio TEXT,
    profile_picture_url TEXT,
    joined_at TIMESTAMP,
    last_seen_at TIMESTAMP,
    status VARCHAR(50),  -- active, inactive, banned
    total_posts INTEGER DEFAULT 0,
    total_comments INTEGER DEFAULT 0,
    reputation_score INTEGER DEFAULT 0,
    community_role VARCHAR(50),  -- member, moderator, admin
    tags TEXT[],
    location VARCHAR(255),
    timezone VARCHAR(100),
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- Spaces/Groups Table (Circle communities have spaces)
CREATE TABLE IF NOT EXISTS circle_lms.spaces (
    id VARCHAR(50) PRIMARY KEY,
    name VARCHAR(255),
    slug VARCHAR(255) UNIQUE,
    description TEXT,
    space_type VARCHAR(50),  -- course, discussion, event
    is_private BOOLEAN DEFAULT FALSE,
    member_count INTEGER DEFAULT 0,
    post_count INTEGER DEFAULT 0,
    created_at TIMESTAMP,
    updated_at TIMESTAMP DEFAULT NOW()
);

-- Courses Table
CREATE TABLE IF NOT EXISTS circle_lms.courses (
    id VARCHAR(50) PRIMARY KEY,
    space_id VARCHAR(50) REFERENCES circle_lms.spaces(id),
    name VARCHAR(255),
    description TEXT,
    instructor_id VARCHAR(50) REFERENCES circle_lms.members(id),
    status VARCHAR(50),  -- draft, published, archived
    thumbnail_url TEXT,
    enrolled_count INTEGER DEFAULT 0,
    completion_rate DECIMAL(5,2),
    duration_hours DECIMAL(6,2),
    difficulty_level VARCHAR(50),  -- beginner, intermediate, advanced
    tags TEXT[],
    created_at TIMESTAMP,
    published_at TIMESTAMP,
    updated_at TIMESTAMP DEFAULT NOW()
);

-- Lessons/Sections Table
CREATE TABLE IF NOT EXISTS circle_lms.lessons (
    id VARCHAR(50) PRIMARY KEY,
    course_id VARCHAR(50) REFERENCES circle_lms.courses(id) ON DELETE CASCADE,
    title VARCHAR(255),
    description TEXT,
    lesson_type VARCHAR(50),  -- video, text, quiz, assignment
    content_url TEXT,
    content_text TEXT,
    duration_minutes INTEGER,
    order_index INTEGER,
    is_required BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP,
    updated_at TIMESTAMP DEFAULT NOW()
);

-- Course Enrollments
CREATE TABLE IF NOT EXISTS circle_lms.enrollments (
    id VARCHAR(50) PRIMARY KEY,
    member_id VARCHAR(50) REFERENCES circle_lms.members(id),
    course_id VARCHAR(50) REFERENCES circle_lms.courses(id),
    enrolled_at TIMESTAMP,
    completed_at TIMESTAMP,
    last_accessed_at TIMESTAMP,
    status VARCHAR(50),  -- enrolled, in_progress, completed, dropped
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    UNIQUE(member_id, course_id)
);

-- Lesson Progress Tracking
CREATE TABLE IF NOT EXISTS circle_lms.lesson_progress (
    id VARCHAR(50) PRIMARY KEY,
    enrollment_id VARCHAR(50) REFERENCES circle_lms.enrollments(id) ON DELETE CASCADE,
    lesson_id VARCHAR(50) REFERENCES circle_lms.lessons(id),
    member_id VARCHAR(50) REFERENCES circle_lms.members(id),
    status VARCHAR(50),  -- not_started, in_progress, completed
    progress_percent DECIMAL(5,2) DEFAULT 0,
    time_spent_minutes INTEGER DEFAULT 0,
    started_at TIMESTAMP,
    completed_at TIMESTAMP,
    last_accessed_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    UNIQUE(enrollment_id, lesson_id)
);

-- Posts/Discussions Table
CREATE TABLE IF NOT EXISTS circle_lms.posts (
    id VARCHAR(50) PRIMARY KEY,
    space_id VARCHAR(50) REFERENCES circle_lms.spaces(id),
    author_id VARCHAR(50) REFERENCES circle_lms.members(id),
    title VARCHAR(500),
    body TEXT,
    post_type VARCHAR(50),  -- discussion, question, announcement
    is_pinned BOOLEAN DEFAULT FALSE,
    likes_count INTEGER DEFAULT 0,
    comments_count INTEGER DEFAULT 0,
    views_count INTEGER DEFAULT 0,
    tags TEXT[],
    created_at TIMESTAMP,
    updated_at TIMESTAMP DEFAULT NOW()
);

-- Comments Table
CREATE TABLE IF NOT EXISTS circle_lms.comments (
    id VARCHAR(50) PRIMARY KEY,
    post_id VARCHAR(50) REFERENCES circle_lms.posts(id) ON DELETE CASCADE,
    author_id VARCHAR(50) REFERENCES circle_lms.members(id),
    body TEXT,
    likes_count INTEGER DEFAULT 0,
    created_at TIMESTAMP,
    updated_at TIMESTAMP DEFAULT NOW()
);

-- Events Table
CREATE TABLE IF NOT EXISTS circle_lms.events (
    id VARCHAR(50) PRIMARY KEY,
    space_id VARCHAR(50) REFERENCES circle_lms.spaces(id),
    organizer_id VARCHAR(50) REFERENCES circle_lms.members(id),
    name VARCHAR(255),
    description TEXT,
    event_type VARCHAR(50),  -- webinar, workshop, office_hours
    start_time TIMESTAMP,
    end_time TIMESTAMP,
    timezone VARCHAR(100),
    location VARCHAR(255),  -- virtual link or physical location
    max_attendees INTEGER,
    rsvp_count INTEGER DEFAULT 0,
    status VARCHAR(50),  -- upcoming, live, completed, cancelled
    created_at TIMESTAMP,
    updated_at TIMESTAMP DEFAULT NOW()
);

-- Event RSVPs
CREATE TABLE IF NOT EXISTS circle_lms.event_rsvps (
    id VARCHAR(50) PRIMARY KEY,
    event_id VARCHAR(50) REFERENCES circle_lms.events(id) ON DELETE CASCADE,
    member_id VARCHAR(50) REFERENCES circle_lms.members(id),
    rsvp_status VARCHAR(50),  -- yes, no, maybe
    attended BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP,
    updated_at TIMESTAMP DEFAULT NOW(),
    UNIQUE(event_id, member_id)
);

-- Create indexes for performance
CREATE INDEX IF NOT EXISTS idx_members_status ON circle_lms.members(status);
CREATE INDEX IF NOT EXISTS idx_members_joined_at ON circle_lms.members(joined_at);
CREATE INDEX IF NOT EXISTS idx_courses_status ON circle_lms.courses(status);
CREATE INDEX IF NOT EXISTS idx_courses_space_id ON circle_lms.courses(space_id);
CREATE INDEX IF NOT EXISTS idx_lessons_course_id ON circle_lms.lessons(course_id);
CREATE INDEX IF NOT EXISTS idx_enrollments_member_id ON circle_lms.enrollments(member_id);
CREATE INDEX IF NOT EXISTS idx_enrollments_course_id ON circle_lms.enrollments(course_id);
CREATE INDEX IF NOT EXISTS idx_enrollments_status ON circle_lms.enrollments(status);
CREATE INDEX IF NOT EXISTS idx_lesson_progress_member_id ON circle_lms.lesson_progress(member_id);
CREATE INDEX IF NOT EXISTS idx_lesson_progress_lesson_id ON circle_lms.lesson_progress(lesson_id);
CREATE INDEX IF NOT EXISTS idx_lesson_progress_status ON circle_lms.lesson_progress(status);
CREATE INDEX IF NOT EXISTS idx_posts_space_id ON circle_lms.posts(space_id);
CREATE INDEX IF NOT EXISTS idx_posts_author_id ON circle_lms.posts(author_id);
CREATE INDEX IF NOT EXISTS idx_comments_post_id ON circle_lms.comments(post_id);
CREATE INDEX IF NOT EXISTS idx_events_start_time ON circle_lms.events(start_time);
CREATE INDEX IF NOT EXISTS idx_events_space_id ON circle_lms.events(space_id);

-- Create materialized view for course analytics
CREATE MATERIALIZED VIEW IF NOT EXISTS circle_lms.course_analytics AS
SELECT
    c.id as course_id,
    c.name as course_name,
    c.instructor_id,
    COUNT(DISTINCT e.member_id) as total_enrolled,
    COUNT(DISTINCT CASE WHEN e.status = 'completed' THEN e.member_id END) as total_completed,
    ROUND(
        COUNT(DISTINCT CASE WHEN e.status = 'completed' THEN e.member_id END)::NUMERIC /
        NULLIF(COUNT(DISTINCT e.member_id), 0) * 100,
        2
    ) as completion_rate,
    AVG(lp.progress_percent) as avg_progress,
    SUM(lp.time_spent_minutes) as total_time_spent_minutes,
    COUNT(DISTINCT l.id) as total_lessons
FROM circle_lms.courses c
LEFT JOIN circle_lms.enrollments e ON c.id = e.course_id
LEFT JOIN circle_lms.lessons l ON c.id = l.course_id
LEFT JOIN circle_lms.lesson_progress lp ON e.id = lp.enrollment_id
GROUP BY c.id, c.name, c.instructor_id;

CREATE UNIQUE INDEX IF NOT EXISTS idx_course_analytics_course_id ON circle_lms.course_analytics(course_id);

-- Create materialized view for student analytics
CREATE MATERIALIZED VIEW IF NOT EXISTS circle_lms.student_analytics AS
SELECT
    m.id as member_id,
    m.name as member_name,
    m.email,
    COUNT(DISTINCT e.course_id) as courses_enrolled,
    COUNT(DISTINCT CASE WHEN e.status = 'completed' THEN e.course_id END) as courses_completed,
    ROUND(
        COUNT(DISTINCT CASE WHEN e.status = 'completed' THEN e.course_id END)::NUMERIC /
        NULLIF(COUNT(DISTINCT e.course_id), 0) * 100,
        2
    ) as completion_rate,
    SUM(lp.time_spent_minutes) as total_learning_minutes,
    COUNT(DISTINCT p.id) as total_posts,
    COUNT(DISTINCT c2.id) as total_comments,
    m.reputation_score,
    m.joined_at
FROM circle_lms.members m
LEFT JOIN circle_lms.enrollments e ON m.id = e.member_id
LEFT JOIN circle_lms.lesson_progress lp ON m.id = lp.member_id
LEFT JOIN circle_lms.posts p ON m.id = p.author_id
LEFT JOIN circle_lms.comments c2 ON m.id = c2.author_id
GROUP BY m.id, m.name, m.email, m.reputation_score, m.joined_at;

CREATE UNIQUE INDEX IF NOT EXISTS idx_student_analytics_member_id ON circle_lms.student_analytics(member_id);

-- Function to refresh materialized views
CREATE OR REPLACE FUNCTION circle_lms.refresh_analytics_views()
RETURNS void AS $$
BEGIN
    REFRESH MATERIALIZED VIEW CONCURRENTLY circle_lms.course_analytics;
    REFRESH MATERIALIZED VIEW CONCURRENTLY circle_lms.student_analytics;
END;
$$ LANGUAGE plpgsql;
