"""
Circle LMS Semantic Model

Defines the database schema and relationships for Circle.so Learning Management System data.
"""

import json

# ============================================================================
# Semantic Model for Circle LMS
# ============================================================================
CIRCLE_LMS_SEMANTIC_MODEL = {
    "database": "Circle LMS",
    "description": "Learning Management System with students, courses, lessons, progress tracking, community posts, and events",
    "schema": "circle_lms",
    "tables": [
        {
            "table_name": "members",
            "table_description": "Students and community members with profile information, activity stats, and engagement metrics",
            "columns": [
                "id", "email", "name", "headline", "bio", "profile_picture_url",
                "joined_at", "last_seen_at", "status", "total_posts", "total_comments",
                "reputation_score", "community_role", "tags", "location", "timezone",
                "created_at", "updated_at"
            ]
        },
        {
            "table_name": "spaces",
            "table_description": "Community spaces/groups that organize courses, discussions, and events",
            "columns": [
                "id", "name", "slug", "description", "space_type", "is_private",
                "member_count", "post_count", "created_at", "updated_at"
            ]
        },
        {
            "table_name": "courses",
            "table_description": "Learning courses with enrollment data, completion rates, and instructor information",
            "columns": [
                "id", "space_id", "name", "description", "instructor_id", "status",
                "thumbnail_url", "enrolled_count", "completion_rate", "duration_hours",
                "difficulty_level", "tags", "created_at", "published_at", "updated_at"
            ]
        },
        {
            "table_name": "lessons",
            "table_description": "Individual course lessons/sections with content, type, and duration",
            "columns": [
                "id", "course_id", "title", "description", "lesson_type", "content_url",
                "content_text", "duration_minutes", "order_index", "is_required",
                "created_at", "updated_at"
            ]
        },
        {
            "table_name": "enrollments",
            "table_description": "Student course enrollments tracking enrollment date, completion status, and last access",
            "columns": [
                "id", "member_id", "course_id", "enrolled_at", "completed_at",
                "last_accessed_at", "status", "created_at", "updated_at"
            ]
        },
        {
            "table_name": "lesson_progress",
            "table_description": "Detailed progress tracking for each lesson including completion status, time spent, and progress percentage",
            "columns": [
                "id", "enrollment_id", "lesson_id", "member_id", "status",
                "progress_percent", "time_spent_minutes", "started_at", "completed_at",
                "last_accessed_at", "created_at", "updated_at"
            ]
        },
        {
            "table_name": "posts",
            "table_description": "Community posts, discussions, questions, and announcements with engagement metrics",
            "columns": [
                "id", "space_id", "author_id", "title", "body", "post_type",
                "is_pinned", "likes_count", "comments_count", "views_count",
                "tags", "created_at", "updated_at"
            ]
        },
        {
            "table_name": "comments",
            "table_description": "Comments and replies on community posts",
            "columns": [
                "id", "post_id", "author_id", "body", "likes_count",
                "created_at", "updated_at"
            ]
        },
        {
            "table_name": "events",
            "table_description": "Learning events such as webinars, workshops, and office hours with scheduling and attendance",
            "columns": [
                "id", "space_id", "organizer_id", "name", "description", "event_type",
                "start_time", "end_time", "timezone", "location", "max_attendees",
                "rsvp_count", "status", "created_at", "updated_at"
            ]
        },
        {
            "table_name": "event_rsvps",
            "table_description": "Event RSVP responses and attendance tracking",
            "columns": [
                "id", "event_id", "member_id", "rsvp_status", "attended",
                "created_at", "updated_at"
            ]
        },
        {
            "table_name": "course_analytics",
            "table_description": "Materialized view with aggregated course analytics including enrollment, completion rates, and engagement",
            "columns": [
                "course_id", "course_name", "instructor_id", "total_enrolled",
                "total_completed", "completion_rate", "avg_progress",
                "total_time_spent_minutes", "total_lessons"
            ]
        },
        {
            "table_name": "student_analytics",
            "table_description": "Materialized view with aggregated student performance and engagement metrics",
            "columns": [
                "member_id", "member_name", "email", "courses_enrolled",
                "courses_completed", "completion_rate", "total_learning_minutes",
                "total_posts", "total_comments", "reputation_score", "joined_at"
            ]
        }
    ],
    "relationships": [
        {"from": "courses", "to": "spaces", "on": "space_id"},
        {"from": "courses", "to": "members", "on": "instructor_id = members.id"},
        {"from": "lessons", "to": "courses", "on": "course_id"},
        {"from": "enrollments", "to": "members", "on": "member_id"},
        {"from": "enrollments", "to": "courses", "on": "course_id"},
        {"from": "lesson_progress", "to": "enrollments", "on": "enrollment_id"},
        {"from": "lesson_progress", "to": "lessons", "on": "lesson_id"},
        {"from": "lesson_progress", "to": "members", "on": "member_id"},
        {"from": "posts", "to": "spaces", "on": "space_id"},
        {"from": "posts", "to": "members", "on": "author_id = members.id"},
        {"from": "comments", "to": "posts", "on": "post_id"},
        {"from": "comments", "to": "members", "on": "author_id = members.id"},
        {"from": "events", "to": "spaces", "on": "space_id"},
        {"from": "events", "to": "members", "on": "organizer_id = members.id"},
        {"from": "event_rsvps", "to": "events", "on": "event_id"},
        {"from": "event_rsvps", "to": "members", "on": "member_id"}
    ],
    "common_queries": [
        {
            "question": "How many active students are there?",
            "sql": "SELECT COUNT(*) FROM circle_lms.members WHERE status = 'active'"
        },
        {
            "question": "What is the average course completion rate?",
            "sql": "SELECT AVG(completion_rate) as avg_completion FROM circle_lms.course_analytics"
        },
        {
            "question": "Which courses have the highest enrollment?",
            "sql": "SELECT course_name, total_enrolled FROM circle_lms.course_analytics ORDER BY total_enrolled DESC LIMIT 10"
        },
        {
            "question": "Who are the top 10 most engaged students?",
            "sql": "SELECT member_name, total_posts + total_comments as engagement_score FROM circle_lms.student_analytics ORDER BY engagement_score DESC LIMIT 10"
        },
        {
            "question": "What's the total time spent learning across all students?",
            "sql": "SELECT SUM(total_learning_minutes) / 60.0 as total_hours FROM circle_lms.student_analytics"
        },
        {
            "question": "Which lessons have the lowest completion rates?",
            "sql": "SELECT l.title, COUNT(CASE WHEN lp.status = 'completed' THEN 1 END)::FLOAT / COUNT(*)::FLOAT * 100 as completion_rate FROM circle_lms.lessons l LEFT JOIN circle_lms.lesson_progress lp ON l.id = lp.lesson_id GROUP BY l.id, l.title HAVING COUNT(*) > 0 ORDER BY completion_rate ASC LIMIT 10"
        },
        {
            "question": "What are the upcoming events?",
            "sql": "SELECT name, start_time, rsvp_count FROM circle_lms.events WHERE status = 'upcoming' AND start_time > NOW() ORDER BY start_time ASC"
        }
    ],
    "query_guidelines": [
        "Use course_analytics and student_analytics materialized views for performance on aggregated queries",
        "Always filter by status when querying members (active, inactive, banned)",
        "Use enrollments.status to filter by enrollment state (enrolled, in_progress, completed, dropped)",
        "Join lesson_progress with enrollments to get detailed student course progress",
        "For time-based queries, use created_at, updated_at, or entity-specific timestamps",
        "Use tags array columns with ANY() or @> operators for tag filtering",
        "Refresh materialized views after bulk updates: SELECT circle_lms.refresh_analytics_views()"
    ]
}

# String version for embedding in prompts
semantic_model_str = json.dumps(CIRCLE_LMS_SEMANTIC_MODEL, indent=2)
