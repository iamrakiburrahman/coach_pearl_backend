from typing import Optional, List
from apps.main.models import Policy

def create_or_update_policy(policy_type: str, content: str) -> Policy:
    """
    Create or update a policy of a specific type.
    """
    policy, created = Policy.objects.update_or_create(
        type=policy_type.upper(),
        defaults={'content': content}
    )
    return policy

def get_policy_by_type(policy_type: str) -> Optional[Policy]:
    """
    Retrieve a policy by its type.
    """
    return Policy.objects.filter(type=policy_type.upper()).first()

def get_all_policies() -> List[Policy]:
    """
    Retrieve all policies.
    """
    return list(Policy.objects.all().order_by('type'))
