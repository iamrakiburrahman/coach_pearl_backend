from django.db import models


class SupportGoal(models.TextChoices):
    STAY_NO_CONTACT = "stay_no_contact", "I need help staying in No Contact"
    GET_EX_BACK = "get_ex_back", "I want to get my soulmate back"
    MOVE_ON = "move_on", "I want to move on"
    COMPLICATED = "complicated", "My situation is complicated"


class RelationshipDuration(models.TextChoices):
    UNDER_3_MONTHS = "under_3_months", "Under 3 Months"
    MONTHS_3_TO_12 = "3_to_12_months", "3 to 12 Months"
    YEARS_1_TO_3 = "1_to_3_years", "1 to 3 Years"
    YEARS_3_TO_10 = "3_to_10_years", "3 to 10 Years"
    OVER_10_YEARS = "10_plus_years", "10+ Years"


class BreakupDuration(models.TextChoices):
    DAYS_0_TO_30 = "0_to_30_days", "0–30 Days"
    MONTHS_1_TO_3 = "1_to_3_months", "1–3 Months"
    MONTHS_4_TO_6 = "4_to_6_months", "4–6 Months"
    MONTHS_7_TO_12 = "7_to_12_months", "7–12 Months"
    YEARS_1_TO_2 = "1_to_2_years", "1–2 Years"
    OVER_2_YEARS = "2_plus_years", "2+ Years"


class ContactStatus(models.TextChoices):
    TOTAL_SILENCE = "total_silence", "Total Silence"
    BREADCRUMBS = "breadcrumbs", "Occasional Breadcrumbs"
    ACTIVE_CONTACT = "active_contact", "Active Contact"
    NECESSARY_CONTACT = "necessary_contact", "Necessary Contact"
    BLOCKED = "blocked", "I'm Blocked"


class MainStruggle(models.TextChoices):
    REACH_OUT = "urge_to_reach_out", "The urge to reach out"
    OVERTHINKING = "intense_overthinking", "Intense overthinking"
    SOCIAL_MEDIA = "checking_socials", "Checking their socials"
    FEELING_LOST = "feeling_lost", "Feeling lost / Not knowing how to move on"


class EmotionalState(models.TextChoices):
    CRISIS = "crisis", "I'm in crisis mode"
    FRAGILE = "fragile", "I'm fragile but holding"
    READY = "ready_to_level_up", "I'm ready to level up"
    STUCK = "stuck", "I'm just... stuck"
