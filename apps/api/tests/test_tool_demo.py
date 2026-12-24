import pytest
from sqlalchemy import func, select
from kflow_db import Contact, ContactTag, DemoJoiner, Enrollment, Order

from tests.course_fixtures import create_course
from tests.test_tool_courses_routes import api_key_headers

PATH = "/api/tools/request_demo"


def setup(client, **policy):
    course = create_course(client, publish=True)
    if policy:
        response = client.patch('/api/admin/settings', json={'demoPolicy': policy})
        assert response.status_code == 200, response.text
    payload = dict(name="Demo Learner", phone="+919876543210", email="demo@example.com",
                   courseId=course['id'], batchId=course['batches'][0]['id'])
    return course, payload, api_key_headers(client)


def test_pending_registration_is_reused_without_tags_or_enrollment(admin_client):
    course, payload, headers = setup(admin_client)
    activity_before = admin_client.get('/api/admin/activity').json()
    response = admin_client.post(PATH, json=payload, headers=headers)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body['outcome'] == 'pending'
    assert body['status'] == 'pending'
    assert 'pending team approval' in body['message']
    assert body['meetUrl'] is None
    assert 'meet.google.com' not in response.text
    payload['phone'] = '9876543210'
    assert admin_client.post(PATH, json=payload, headers=headers).json() == response.json()
    with admin_client.app.state.session_factory() as db:
        joiners = list(db.scalars(select(DemoJoiner)))
        assert len(joiners) == 1
        assert joiners[0].assigned_seat
        assert joiners[0].preferred_batch_id == payload['batchId']
        assert joiners[0].email == payload['email']
        assert db.scalar(select(func.count()).select_from(Contact)) == 1
        for model in (ContactTag, Enrollment, Order):
            assert db.scalar(select(func.count()).select_from(model)) == 0
    assert admin_client.get('/api/admin/activity').json() == activity_before


@pytest.mark.parametrize('send_link', [True, False])
def test_auto_approval_obeys_link_policy(admin_client, send_link):
    course, payload, headers = setup(admin_client, autoApprove=True, sendJoinLink=send_link)
    response = admin_client.post(PATH, json=payload, headers=headers)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body['outcome'] == 'approved'
    assert body['message'].startswith('Your demo registration')
    if send_link:
        assert body['meetUrl'] == 'https://meet.google.com/kflow-demo'
    else:
        assert body['meetUrl'] is None
    assert ('https://meet.google.com/kflow-demo' in response.text) == send_link


@pytest.mark.parametrize('waitlist', [True, False])
def test_pending_reservations_fill_capacity(admin_client, waitlist):
    course, payload, headers = setup(admin_client, waitlistWhenFull=waitlist)
    admin_client.patch(f"/api/admin/courses/{course['id']}/demo", json={'capacity': 1})
    assert admin_client.post(PATH, json=payload, headers=headers).status_code == 200
    payload['phone'] = '+919876543211'
    response = admin_client.post(PATH, json=payload, headers=headers)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body['meetUrl'] is None
    assert 'meet.google.com' not in response.text
    if waitlist:
        assert body['outcome'] == 'waitlisted'
    else:
        assert body['outcome'] == 'full'
    assert ('waitlist' if waitlist else 'full') in body['message']


def test_disabled_draft_and_wrong_batch_are_rejected(admin_client):
    course, payload, headers = setup(admin_client)
    other = create_course(admin_client)
    payload['batchId'] = other['batches'][0]['id']
    assert admin_client.post(PATH, json=payload, headers=headers).status_code == 404
    payload.pop('batchId')
    payload['courseId'] = other['id']
    assert admin_client.post(PATH, json=payload, headers=headers).status_code == 404
    payload['courseId'] = course['id']
    admin_client.patch(f"/api/admin/courses/{course['id']}/demo", json={'enabled': False})
    disabled = admin_client.post(PATH, json=payload, headers=headers)
    assert disabled.status_code == 200, disabled.text
    disabled_body = disabled.json()
    assert disabled_body['outcome'] == 'unavailable'
    assert 'does not currently offer a demo' in disabled_body['message']


def test_auth_identity_and_validation(admin_client):
    _, payload, headers = setup(admin_client)
    assert admin_client.post(PATH, json=payload).status_code == 401
    mismatch = {**headers, 'X-Phone-Number': '+919876543299'}
    assert admin_client.post(PATH, json=payload, headers=mismatch).status_code == 400
    for overrides in ({'email': None}, {'name': '  '}, {'email': 'bad'}):
        assert admin_client.post(PATH, json={**payload, **overrides}, headers=headers).status_code == 422
    for phone in ('{{phone_number}}', 'unknown'):
        assert admin_client.post(PATH, json={**payload, 'phone': phone}, headers=headers).status_code == 400


def test_attendance_cap_and_rejected_request_are_preserved(admin_client):
    _, payload, headers = setup(admin_client)
    admin_client.post(PATH, json=payload, headers=headers)
    with admin_client.app.state.session_factory() as db:
        row = db.scalar(select(DemoJoiner))
        row.status = 'rejected'
        db.commit()
    response = admin_client.post(PATH, json=payload, headers=headers)
    assert response.json()['outcome'] == 'rejected'
    assert 'rejected' in response.json()['message']
    with admin_client.app.state.session_factory() as db:
        row = db.scalar(select(DemoJoiner))
        row.history = [{'date': '2026-12-01', 'attended': True}]
        db.commit()
    response = admin_client.post(PATH, json=payload, headers=headers)
    assert response.status_code == 200, response.text
    assert response.json()['outcome'] == 'allowance_exhausted'
    assert 'already used your demo allowance' in response.json()['message']


def test_admin_approval_honors_reserved_seats(admin_client):
    course, payload, headers = setup(admin_client)
    base = f"/api/admin/courses/{course['id']}/demo"
    admin_client.patch(base, json={'capacity': 1})
    admin_client.post(PATH, json=payload, headers=headers)
    second = admin_client.post(base + '/joiners', json={
        'name': 'Second', 'phone': '+919876543299',
    }).json()['joiner']
    response = admin_client.post(base + f"/joiners/{second['id']}/decision", json={'action': 'approve'})
    assert response.status_code == 409, response.text
    with admin_client.app.state.session_factory() as db:
        first_id = db.scalar(select(DemoJoiner.id).where(DemoJoiner.phone == payload['phone']))
    # Rejecting the unreserved admin request frees the existing reservation
    # for approval; approving it must not count its own seat twice.
    admin_client.post(base + f"/joiners/{second['id']}/decision", json={'action': 'reject'})
    response = admin_client.post(base + f"/joiners/{first_id}/decision", json={'action': 'approve'})
    assert response.status_code == 200, response.text


def test_zero_capacity_and_allowance_mean_unlimited(admin_client):
    course, payload, headers = setup(admin_client, autoApprove=True)
    admin_client.patch(f"/api/admin/courses/{course['id']}/demo",
                       json={'capacity': 0, 'maxPerLearner': 0})
    for phone in ('+919876543210', '+919876543211'):
        response = admin_client.post(PATH, json={**payload, 'phone': phone}, headers=headers)
        assert response.status_code == 200
        assert response.json()['outcome'] == 'approved'
    with admin_client.app.state.session_factory() as db:
        row = db.scalar(select(DemoJoiner).where(DemoJoiner.phone == payload['phone']))
        row.history = [{'date': '2026-12-01', 'attended': True}]
        db.commit()
    assert admin_client.post(PATH, json=payload, headers=headers).status_code == 200
