# Copyright Contributors to the Beaker project.
# SPDX-License-Identifier: GPL-2.0-or-later

from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from sqlalchemy.orm import contains_eager, with_polymorphic
from sqlalchemy.sql import select

from bkr.server.core.paging import paginate
from bkr.server.core.schemas import Page
from bkr.server.database import AnySession
from bkr.server.model import (
    LabController,
    Recipe,
    RecipeResource,
    RecipeSet,
    RecipeTask,
    VirtResource,
    Watchdog,
)
from bkr.server.watchdogs.schemas import WatchdogListQuery

_Resource = with_polymorphic(RecipeResource, [VirtResource])
_COLUMNS = {
    "id": Watchdog.id,
    "job_id": RecipeSet.job_id,
    "recipe_id": Recipe.id,
    "system": _Resource.fqdn,
    "lab_controller": LabController.fqdn,
    "task": RecipeTask.name,
    "kill_time": Watchdog.kill_time,
}


@dataclass(frozen=True)
class OpenStackInstance:
    id: str
    floating_ip: str
    url: str | None


@dataclass(frozen=True)
class WatchdogItem:
    id: int
    job_id: int
    recipe_id: int
    system: str | None
    system_type: Literal["system", "virt", "guest"] | None
    openstack_instance: OpenStackInstance | None
    lab_controller: str | None
    task: str | None
    task_id: int | None
    kill_time: datetime


def _to_openstack_instance(resource: RecipeResource | None) -> OpenStackInstance | None:
    if not isinstance(resource, VirtResource):
        return None
    return OpenStackInstance(
        id=str(resource.instance_id), floating_ip=str(resource.floating_ip), url=resource.href
    )


def _to_item(
    id: int,
    job_id: int,
    recipe_id: int,
    resource: RecipeResource | None,
    lab_controller: str | None,
    task: str | None,
    task_id: int | None,
    kill_time: datetime | None,
) -> WatchdogItem:
    assert kill_time is not None
    return WatchdogItem(
        id=id,
        job_id=job_id,
        recipe_id=recipe_id,
        system=resource.fqdn if resource else None,
        system_type=resource.type.value if resource else None,
        openstack_instance=_to_openstack_instance(resource),
        lab_controller=lab_controller,
        task=task,
        task_id=task_id,
        kill_time=kill_time,
    )


def list_active_watchdogs(session: AnySession, query: WatchdogListQuery) -> Page[WatchdogItem]:
    """Return one page of the active watchdogs, sorted by job and recipe."""
    statement = (
        select(
            Watchdog.id,
            RecipeSet.job_id,
            Recipe.id,
            _Resource,
            LabController.fqdn,
            RecipeTask.name,
            RecipeTask.task_id,
            Watchdog.kill_time,
        )
        .join(Watchdog.recipe)
        .join(Recipe.recipeset)
        .outerjoin(RecipeSet.lab_controller)
        .outerjoin(Recipe.resource.of_type(_Resource))
        .outerjoin(Watchdog.recipetask)
        .options(contains_eager(_Resource.recipe))
        .where(Watchdog.kill_time.is_not(None), RecipeSet.has_active_watchdog())
    )
    return paginate(
        session,
        statement,
        _COLUMNS,
        query,
        lambda row: _to_item(*row),
        default_order=[RecipeSet.job_id, Recipe.id, Watchdog.id],
    )
