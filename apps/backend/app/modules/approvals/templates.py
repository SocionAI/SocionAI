"""
Built-In Approval Workflow Templates Covering Common Enterprise & Agency Topologies.
Administrators can instantiate and customize these workflows without hardcoded limits.
"""

from __future__ import annotations

from app.modules.approvals.schemas import (
    ApprovalWorkflowStageCreateDTO,
    ReviewerTargetSpecDTO,
    StageConditionSpecDTO,
    WorkflowTemplateDTO,
)


def list_workflow_templates() -> list[WorkflowTemplateDTO]:
    """Returns reusable starter approval workflow templates."""
    return [
        WorkflowTemplateDTO(
            template_key="quick_single_approver",
            name="Quick Single Approver",
            description="Lightweight single-stage review where any authorized Marketing or Business Manager can approve before publishing.",
            category="ESSENTIAL",
            applicable_content_types=["*"],
            applicable_platforms=["*"],
            allow_self_approval=False,
            allow_bulk_approval=True,
            rejection_behavior="STOP_WORKFLOW",
            revision_behavior="RESET_ALL_STAGES",
            stages=[
                ApprovalWorkflowStageCreateDTO(
                    stage_order=1,
                    stage_key="manager_review",
                    name="Marketing / Business Manager Review",
                    description="Any assigned manager grants publishing sign-off.",
                    stage_type="SINGLE",
                    is_mandatory=True,
                    approval_rule="ANY_ONE",
                    required_approvals_count=1,
                    reviewer_targets=[
                        ReviewerTargetSpecDTO(
                            target_type="BUSINESS_MANAGER",
                            label="Business Managers",
                        ),
                        ReviewerTargetSpecDTO(
                            target_type="ROLE",
                            role="MARKETING_MANAGER",
                            label="Marketing Managers",
                        ),
                    ],
                    sla_hours=24,
                    reminder_hours_before_due=4,
                )
            ],
        ),
        WorkflowTemplateDTO(
            template_key="sequential_marketing_owner",
            name="Sequential Marketing -> Business Owner",
            description="Two-stage sequential chain: Marketing Manager validates campaign quality, then Business Owner grants final approval.",
            category="SEQUENTIAL",
            applicable_content_types=["SOCIAL_POST", "BLOG_ARTICLE", "ADVERTISING_COPY"],
            applicable_platforms=["*"],
            allow_self_approval=False,
            allow_bulk_approval=True,
            rejection_behavior="STOP_WORKFLOW",
            revision_behavior="RESET_ALL_STAGES",
            stages=[
                ApprovalWorkflowStageCreateDTO(
                    stage_order=1,
                    stage_key="marketing_review",
                    name="Marketing Manager Review",
                    stage_type="SEQUENTIAL",
                    is_mandatory=True,
                    approval_rule="ANY_ONE",
                    required_approvals_count=1,
                    reviewer_targets=[
                        ReviewerTargetSpecDTO(
                            target_type="ROLE",
                            role="MARKETING_MANAGER",
                            label="Marketing Managers",
                        )
                    ],
                    sla_hours=24,
                    reminder_hours_before_due=4,
                ),
                ApprovalWorkflowStageCreateDTO(
                    stage_order=2,
                    stage_key="owner_final_approval",
                    name="Business Owner Final Sign-Off",
                    stage_type="SEQUENTIAL",
                    is_mandatory=True,
                    approval_rule="ANY_ONE",
                    required_approvals_count=1,
                    reviewer_targets=[
                        ReviewerTargetSpecDTO(
                            target_type="ROLE",
                            role="BUSINESS_OWNER",
                            label="Business Owners",
                        ),
                        ReviewerTargetSpecDTO(
                            target_type="ROLE",
                            role="OWNER",
                            label="Organization Owners",
                        ),
                    ],
                    sla_hours=48,
                    reminder_hours_before_due=6,
                ),
            ],
        ),
        WorkflowTemplateDTO(
            template_key="parallel_brand_and_final",
            name="Parallel Marketing + Brand Review -> Final Approver",
            description="Parallel cross-functional stage requiring sign-off before advancing to final leadership sign-off.",
            category="PARALLEL",
            applicable_content_types=["*"],
            applicable_platforms=["linkedin", "meta_instagram", "youtube", "*"],
            allow_self_approval=False,
            allow_bulk_approval=False,
            rejection_behavior="STOP_WORKFLOW",
            revision_behavior="RESET_ALL_STAGES",
            stages=[
                ApprovalWorkflowStageCreateDTO(
                    stage_order=1,
                    stage_key="parallel_brand_marketing",
                    name="Parallel Brand & Marketing Sign-Off",
                    description="All assigned managers & branch leads approve concurrently.",
                    stage_type="PARALLEL",
                    is_mandatory=True,
                    approval_rule="ALL_REVIEWERS",
                    required_approvals_count=1,
                    reviewer_targets=[
                        ReviewerTargetSpecDTO(
                            target_type="ROLE",
                            role="MARKETING_MANAGER",
                            label="Marketing Managers",
                        ),
                        ReviewerTargetSpecDTO(
                            target_type="BUSINESS_MANAGER",
                            label="Business Managers",
                        ),
                    ],
                    sla_hours=24,
                    reminder_hours_before_due=4,
                    allow_bulk=False,
                ),
                ApprovalWorkflowStageCreateDTO(
                    stage_order=2,
                    stage_key="final_approver",
                    name="Executive Final Sign-Off",
                    stage_type="SEQUENTIAL",
                    is_mandatory=True,
                    approval_rule="ANY_ONE",
                    required_approvals_count=1,
                    reviewer_targets=[
                        ReviewerTargetSpecDTO(
                            target_type="ROLE",
                            role="ADMIN",
                            label="Organization Admins",
                        ),
                        ReviewerTargetSpecDTO(
                            target_type="ROLE",
                            role="OWNER",
                            label="Organization Owners",
                        ),
                    ],
                    sla_hours=48,
                    reminder_hours_before_due=8,
                ),
            ],
        ),
        WorkflowTemplateDTO(
            template_key="conditional_branch_compliance",
            name="Conditional Branch & Sensitive Claim Governance",
            description="Applies Branch Manager sign-off plus conditional compliance check for sensitive keywords or paid channels, with optional executive preview.",
            category="CONDITIONAL",
            applicable_content_types=["*"],
            applicable_platforms=["*"],
            allow_self_approval=False,
            allow_bulk_approval=True,
            rejection_behavior="STOP_WORKFLOW",
            revision_behavior="RESET_CURRENT_STAGE",
            stages=[
                ApprovalWorkflowStageCreateDTO(
                    stage_order=1,
                    stage_key="branch_manager_gate",
                    name="Branch Manager Local Verification",
                    stage_type="SEQUENTIAL",
                    is_mandatory=True,
                    approval_rule="ANY_ONE",
                    required_approvals_count=1,
                    reviewer_targets=[
                        ReviewerTargetSpecDTO(
                            target_type="BRANCH_MANAGER",
                            label="Branch Managers",
                        )
                    ],
                    sla_hours=24,
                    reminder_hours_before_due=4,
                ),
                ApprovalWorkflowStageCreateDTO(
                    stage_order=2,
                    stage_key="conditional_risk_review",
                    name="Conditional Legal & Claim Check",
                    description="Triggered when posts contain regulated terms or target LinkedIn/X/YouTube.",
                    stage_type="CONDITIONAL",
                    is_mandatory=True,
                    approval_rule="ALL_REVIEWERS",
                    required_approvals_count=1,
                    condition=StageConditionSpecDTO(
                        requires_keywords=["guarantee", "clinical", "offer", "discount", "free"],
                    ),
                    reviewer_targets=[
                        ReviewerTargetSpecDTO(
                            target_type="BUSINESS_MANAGER",
                            label="Business Compliance Reviewers",
                        )
                    ],
                    sla_hours=24,
                    reminder_hours_before_due=4,
                ),
                ApprovalWorkflowStageCreateDTO(
                    stage_order=3,
                    stage_key="optional_leadership_fyi",
                    name="Optional Leadership Review",
                    stage_type="OPTIONAL",
                    is_mandatory=False,
                    approval_rule="ANY_ONE",
                    required_approvals_count=1,
                    reviewer_targets=[
                        ReviewerTargetSpecDTO(
                            target_type="ROLE",
                            role="OWNER",
                            label="Organization Owner (Optional)",
                            is_optional=True,
                        )
                    ],
                    sla_hours=12,
                    reminder_hours_before_due=2,
                ),
            ],
        ),
    ]


def get_workflow_template(template_key: str) -> WorkflowTemplateDTO | None:
    """Finds a built-in template by key."""
    for tpl in list_workflow_templates():
        if tpl.template_key == template_key:
            return tpl
    return None
