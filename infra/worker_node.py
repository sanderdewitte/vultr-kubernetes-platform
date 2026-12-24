import json
import urllib.error
import urllib.request

import pulumi
import ediri_vultr as vultr

from config import Settings
from errors import InfrastructureError
from constants import VULTR_API_VERSION, VULTR_API_TIMEOUT


def extract_node_id(node_pool: dict) -> str:
    """
    Extract and validate the Vultr instance ID from a VKE node pool.
    This setup requires exactly one active worker node.
    """

    nodes = node_pool.get("nodes", [])

    if not nodes:
        raise InfrastructureError(
            message="VKE node pool does not contain any nodes.",
            name="VKE worker node",
            hint="Check the Vultr Kubernetes cluster and node pool.",
        )

    if len(nodes) > 1:
        raise InfrastructureError(
            message=f"Expected exactly one VKE worker node, but found {len(nodes)} nodes.",
            name="VKE worker node",
            hint="This setup assumes a single public entry node.",
        )

    node_id = nodes[0].get("id")

    if not node_id:
        raise InfrastructureError(
            message="VKE worker node does not have a Vultr instance ID.",
            name="VKE worker node",
        )

    return node_id


def get_first_worker_node_id(cluster: vultr.Kubernetes) -> pulumi.Output:
    """
    Return the Vultr instance ID of the first worker node in the VKE node pool.
    This assumes a low-cost setup with exactly one worker node.
    """

    return cluster.node_pools.apply(extract_node_id)


def get_live_worker_node_id(cluster_id: str, api_key: str) -> str:
    """
    Retrieve the active worker node ID directly from the Vultr VKE API.
    """

    node_pools_url = f"https://{VULTR_API_VERSION}/kubernetes/clusters/{cluster_id}/node-pools"
    request = urllib.request.Request(node_pools_url, headers={"Authorization": f"Bearer {api_key}"})

    try:
        with urllib.request.urlopen(request, timeout=VULTR_API_TIMEOUT) as response:
            pools = json.load(response)["node_pools"]
    except (urllib.error.URLError, TimeoutError) as error:
        raise InfrastructureError(
            message=f"Unable to retrieve VKE node pools from Vultr: {error}.",
            name="VKE worker node",
            hint="Check Vultr API availability and network connectivity.",
        ) from error

    active_nodes = [
        node
        for pool in pools
        for node in pool.get("nodes", [])
        if node.get("status") == "active"
    ]

    return extract_node_id({"nodes": active_nodes})


def compare_worker_node_ids(args: tuple[str, str], api_key: str) -> str:
    """
    Compare Pulumi's worker node ID with the live Vultr worker node ID.
    Return the live worker node ID.
    """

    pulumi_node_id, cluster_id = args
    live_node_id = get_live_worker_node_id(cluster_id, api_key)

    if pulumi_node_id != live_node_id:
        pulumi.log.warn(
            "VKE worker node ID mismatch:\n"
            f"         Pulumi state: {pulumi_node_id}\n"
            f"         Vultr API:    {live_node_id}\n"
            "         The worker node may have been replaced outside Pulumi."
        )

    return live_node_id


def get_first_worker_public_ip(settings: Settings, vultr_provider: vultr.Provider, cluster: vultr.Kubernetes) -> pulumi.Output:
    """
    Look up the first VKE worker node as a Vultr instance and return its public IP,
    after comparing Pulumi's worker node ID with the live Vultr worker node ID.
    """

    worker_node_id = pulumi.Output.all(
        get_first_worker_node_id(cluster),
        cluster.id,
    ).apply(lambda args: compare_worker_node_ids(args, settings.vultr_api_key))

    worker_instance = vultr.Instance.get(
        "vke-worker-instance",
        id=worker_node_id,
        opts=pulumi.ResourceOptions(provider=vultr_provider),
    )

    return worker_instance.main_ip
