import os
from http import HTTPStatus

import pytest
from django.contrib.auth.models import Group
from django.db import connection
from django.urls import reverse


def test_admin_redirects_anonymous_visitor_to_login(client):
    index = reverse('admin:index')
    response = client.get(index, follow=True)

    login = reverse('admin:login')
    assert response.redirect_chain == [(f'{login}?next={index}', HTTPStatus.FOUND)]
    assert response.status_code == HTTPStatus.OK
    assert 'form' in response.context


@pytest.mark.django_db
def test_postgresql_uses_isolated_migrated_database():
    with connection.cursor() as cursor:
        cursor.execute('SELECT current_database()')
        database_name = cursor.fetchone()[0]

    assert database_name != os.environ['DB_NAME']
    assert database_name == connection.settings_dict['NAME']

    group = Group.objects.create(name='Grupo de teste')
    assert Group.objects.get(pk=group.pk).name == group.name
