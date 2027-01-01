# Copyright Contributors to the Beaker project.
# SPDX-License-Identifier: GPL-2.0-or-later

from datetime import UTC

from bkr.server.app import app
from bkr.server.core.schemas import Page
from bkr.server.core.validation import ApiResponse, api
from bkr.server.database import session
from bkr.server.watchdogs import queries
from bkr.server.watchdogs.queries import OpenStackInstance, WatchdogItem
from bkr.server.watchdogs.schemas import (
    OpenStackInstanceResponse,
    WatchdogListQuery,
    WatchdogListResponse,
    WatchdogResponse,
)


def _to_instance_response(instance: OpenStackInstance) -> OpenStackInstanceResponse:
    return OpenStackInstanceResponse(
        id=instance.id, floating_ip=instance.floating_ip, url=instance.url
    )


def _to_response(item: WatchdogItem) -> WatchdogResponse:
    instance = item.openstack_instance
    return WatchdogResponse(
        id=item.id,
        job_id=item.job_id,
        recipe_id=item.recipe_id,
        system=item.system,
        system_type=item.system_type,
        openstack_instance=_to_instance_response(instance) if instance else None,
        lab_controller=item.lab_controller,
        task=item.task,
        task_id=item.task_id,
        kill_time=item.kill_time.replace(tzinfo=UTC),
    )


def to_list_response(page: Page[WatchdogItem], query: WatchdogListQuery) -> WatchdogListResponse:
    """Return the page as a response body."""
    return WatchdogListResponse.from_page(
        [_to_response(item) for item in page.entries], page, query
    )


@app.route("/watchdogs/", methods=["GET"], strict_slashes=False)
@api.validate(resp=ApiResponse(HTTP_200=WatchdogListResponse))
def get_watchdogs(query: WatchdogListQuery) -> WatchdogListResponse:
    return to_list_response(queries.list_active_watchdogs(session, query), query)
