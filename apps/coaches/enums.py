from django.db import models

class Specialty(models.TextChoices):
    RELATIONSHIP_COACHING = "relationship_coaching", "Relationship Coaching"
    LIFE_COACHING = "life_coaching", "Life Coaching"
    CAREER_COACHING = "career_coaching", "Career Coaching"
    HEALTH_WELLNESS = "health_wellness", "Health & Wellness"
    DIVORCE_SUPPORT = "divorce_support", "Divorce Support"
    ANXIETY_STRESS = "anxiety_stress", "Anxiety & Stress Management"
    PERSONAL_GROWTH = "personal_growth", "Personal Growth"
    COMMUNICATION_SKILLS = "communication_skills", "Communication Skills"


class CoachingStyle(models.TextChoices):
    DIRECT_HONEST = "direct_honest", "Direct and Honest"
    EMPATHETIC_SOFT = "empathetic_soft", "Empathetic and soft"
    DATA_DRIVEN = "data_driven", "Data-Driven"
    SPIRITUAL = "spiritual", "Spiritual"
    ACTION_ORIENTED = "action_oriented", "Action-Oriented"
