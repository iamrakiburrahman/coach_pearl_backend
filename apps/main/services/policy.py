from typing import Optional, List
from apps.main.models import Policy

def get_policy_by_type(policy_type: str) -> Optional[Policy]:
    """
    Retrieve the policy of a specific type.
    Returns None if the policy does not exist.
    """
    return Policy.objects.filter(type=policy_type.upper()).first()

def get_all_policies() -> List[Policy]:
    """
    Retrieve all policies.
    """
    return list(Policy.objects.all().order_by('type'))
