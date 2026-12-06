def test_persona_purpose_can_be_granted_and_authorized(store):
    token = store.create_invite(
        tenant_id="tenant-a", inviter_id="owner-a",
        requested_purposes=["persona"], requested_operations=["enroll", "generate"],
        commercial_requested=False,
    )
    consent_id = store.accept_invite(
        token, authenticated_subject_id="friend-b", modality="voice",
        asset_id="persona-voice", approved_purposes=["persona"],
        approved_operations=["enroll", "generate"], commercial_approved=False,
        consent_attestation="consent:friend-b:persona-voice",
        liveness_attestation="live:friend-b:persona-voice",
    )
    grant = store.authorize(
        tenant_id="tenant-a", authenticated_requester_id="owner-a",
        asset_id="persona-voice", purpose="persona", operation="generate",
    )
    assert grant["consent_id"] == consent_id
    assert grant["modality"] == "voice"


def test_persona_self_enrollment_is_scoped_and_revocable(store):
    consent_id = store.create_self_consent(
        tenant_id="tenant-a", authenticated_subject_id="owner-a",
        asset_id="self-persona-voice", modality="voice",
        allowed_purposes=["persona"], allowed_operations=["enroll", "generate"],
        commercial_permitted=False,
        consent_attestation="consent:owner-a:self-persona-voice",
    )
    grant = store.authorize(
        tenant_id="tenant-a", authenticated_requester_id="owner-a",
        asset_id="self-persona-voice", purpose="persona", operation="generate",
    )
    assert grant["consent_id"] == consent_id
    store.revoke(tenant_id="tenant-a", authenticated_actor_id="owner-a",
                 asset_id="self-persona-voice")
    with pytest.raises(ConsentPolicyError, match="revoked"):
        store.authorize(
            tenant_id="tenant-a", authenticated_requester_id="owner-a",
            asset_id="self-persona-voice", purpose="persona", operation="generate",
        )


def test_persona_purpose_cannot_be_escalated_from_other_invite_scope(store):
    token = store.create_invite(
        tenant_id="tenant-a", inviter_id="owner-a",
        requested_purposes=["movies"], requested_operations=["enroll", "generate"],
        commercial_requested=False,
    )
    with pytest.raises(ConsentPolicyError, match="exceed"):
        store.accept_invite(
            token, authenticated_subject_id="friend-b", modality="voice",
            asset_id="persona-voice", approved_purposes=["persona"],
            approved_operations=["enroll", "generate"], commercial_approved=False,
            consent_attestation="consent:friend-b:persona-voice",
            liveness_attestation="live:friend-b:persona-voice",
        )
