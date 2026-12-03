"""Reviewed, explicit SDK operations. Never infer delete APIs from resource names."""
from dataclasses import dataclass, asdict

@dataclass(frozen=True)
class Adapter:
    key: str
    service: str
    version: str
    list_op: str
    items: str
    id_path: str
    delete_op: str | None
    delete_args: dict
    order: int = 50
    pagination: str = "offset"
    list_args: dict | None = None
    parent: str | None = None
    parent_arg: str | None = None
    name_path: str = "name"
    # Audit-only entries keep visible paid resources that have no reviewed teardown.
    note: str = ""
    pre_delete: tuple | None = None
    # API page-size limits documented in the official SDK request models.
    max_page_size: int | None = None
    page_size_choices: tuple | None = None


def A(key, service, version, list_op, items, delete_op, arg, *, id_path="id", **kw):
    args = {arg: "$id"} if isinstance(arg, str) else arg
    return Adapter(key, service, version, list_op, items, id_path, delete_op, args, **kw)

CATALOG = [
    A("as.groups", "as", "v1", "ListScalingGroups", "scaling_groups", "DeleteScalingGroup",
      {"scaling_group_id": "$id", "force_delete": "yes"}, id_path="scaling_group_id",
      order=10, pagination="start_number", note="Controller; force deletion. ECS swept separately."),
    A("cce.clusters", "cce", "v3", "ListClusters", "items", "DeleteCluster",
      {"cluster_id": "$id", "delete_efs": "true", "delete_evs": "true",
       "delete_eni": "true", "delete_net": "true", "delete_obs": "false",
       "delete_sfs": "true", "delete_sfs30": "true", "ondemand_node_policy": "delete",
       "periodic_node_policy": "retain", "lts_reclaim_policy": "Delete_Log_Group"},
      id_path="metadata.uid", name_path="metadata.name", order=10, pagination="none",
      note="Cascade storage/network deletion. Periodic nodes require BSS unsubscription."),
    A("functiongraph.functions", "functiongraph", "v2", "ListFunctions", "functions", "DeleteFunction",
      "function_urn", id_path="func_urn", order=20, pagination="function_marker", name_path="func_name"),
    A("modelarts.notebooks", "modelarts", "v1", "ListNotebooks", "data", "DeleteNotebook", "id", order=20, pre_delete=("StopNotebook", {"id": "$id"}),
      page_size_choices=(10, 20, 50)),
    A("modelarts.inference", "modelarts", "v1", "ListInferServices", "data", "BatchDeleteInferServices",
      {"body": {"service_ids": ["$id"]}}, order=20,
      pre_delete=("StopInferService", {"service_id": "$id"})),
    A("modelarts.training", "modelarts", "v1", "ListTrainingJobs", "items", "DeleteTrainingJob", "training_job_id",
      id_path="metadata.id", name_path="metadata.name", pagination="body_offset", order=20,
      pre_delete=("StopTrainingJob", {"training_job_id": "$id", "body": {"action_type": "terminate"}})),
    A("modelarts.pools", "modelarts", "v1", "ListPools", "items", "DeletePool", "pool_name",
      id_path="metadata.name", name_path="metadata.name", order=35, pagination="none"),
    A("ecs.servers", "ecs", "v2", "ListServersDetails", "servers", "DeleteServers",
      {"body": {"servers": [{"id": "$id"}], "delete_publicip": True, "delete_volume": True}},
      order=40, pagination="page", note="ListServersDetails offset is a page number starting at 1."),
    A("ddm.instances", "ddm", "v1", "ListInstances", "instances", "DeleteInstance",
      {"instance_id": "$id", "delete_rds_data": "true"}, order=30),
    A("rds.instances", "rds", "v3", "ListInstances", "instances", "DeleteInstance", "instance_id", order=40),
    A("gaussdb.mysql", "gaussdb", "v3", "ListGaussMySqlInstances", "instances", "DeleteGaussMySqlInstance", "instance_id", order=40),
    A("gaussdb.opengauss", "gaussdbforopengauss", "v3", "ListInstances", "instances", "DeleteInstance", "instance_id", order=40),
    A("dds.instances", "dds", "v3", "ListInstances", "instances", "DeleteInstance", "instance_id", order=40),
    A("dws.clusters", "dws", "v2", "ListClusters", "clusters", "DeleteCluster",
      {"cluster_id": "$id", "body": {"keep_last_manual_snapshot": 0}}, order=40, pagination="none"),
    A("dcs.instances", "dcs", "v2", "ListInstances", "instances", "DeleteSingleInstance", "instance_id", order=40,
      id_path="instance_id"),
    A("kafka.instances", "kafka", "v2", "ListInstances", "instances", "DeleteInstance", "instance_id", id_path="instance_id", order=40,
      max_page_size=50),
    A("rabbitmq.instances", "rabbitmq", "v2", "ListInstancesDetails", "instances", "DeleteInstance", "instance_id", id_path="instance_id", order=40,
      max_page_size=50),
    A("rocketmq.instances", "rocketmq", "v2", "ListInstances", "instances", "DeleteInstance", "instance_id", id_path="instance_id", order=40,
      max_page_size=50),
    A("css.clusters", "css", "v1", "ListClustersDetails", "clusters", "DeleteCluster", "cluster_id", order=40,
      pagination="offset_from_1", note="ListClustersDetails offset starts at 1."),
    A("cbr.backups", "cbr", "v1", "ListBackups", "backups", "DeleteBackup", "backup_id", order=50),
    A("cbr.vaults", "cbr", "v1", "ListVault", "vaults", "DeleteVault", "vault_id", order=55),
    A("rds.backups", "rds", "v3", "ListBackups", "backups", "DeleteManualBackup", "backup_id",
      list_args={"backup_type": "manual"}, parent="rds.instances", parent_arg="instance_id", order=35),
    A("gaussdb.opengauss_backups", "gaussdbforopengauss", "v3", "ListBackups", "backups", "DeleteManualBackup", "backup_id",
      list_args={"backup_type": "manual"}, order=55),
    A("dds.backups", "dds", "v3", "ListBackups", "backups", "DeleteManualBackup", "backup_id",
      list_args={"backup_type": "Manual"}, order=55),
    A("ddm.backups", "ddm", "v1", "ListBackups", "backups", "DeleteBackup", "backup_id", order=55),
    A("dws.snapshots", "dws", "v2", "ListSnapshots", "snapshots", "DeleteSnapshot", "snapshot_id", order=55, pagination="none"),
    A("evs.snapshots", "evs", "v2", "ListSnapshots", "snapshots", "DeleteSnapshot", "snapshot_id", order=55),
    A("evs.volumes", "evs", "v2", "ListVolumes", "volumes", "DeleteVolume", "volume_id", order=60),
    A("sfsturbo.shares", "sfsturbo", "v1", "ListShares", "shares", "DeleteShare", "share_id", order=60),
    A("ims.images", "ims", "v2", "ListImages", "images", "GlanceDeleteImage",
      {"image_id": "$id", "body": {"delete_backup": True}}, pagination="marker", order=60,
      list_args={"imagetype": "private", "owner": "$domain_id"}),
    A("nat.snat", "nat", "v2", "ListNatGatewaySnatRules", "snat_rules", "DeleteNatGatewaySnatRule",
      {"nat_gateway_id": "$data.nat_gateway_id", "snat_rule_id": "$id"}, pagination="marker", order=65),
    A("nat.dnat", "nat", "v2", "ListNatGatewayDnatRules", "dnat_rules", "DeleteNatGatewayDnatRule",
      {"nat_gateway_id": "$data.nat_gateway_id", "dnat_rule_id": "$id"}, pagination="marker", order=65),
    A("nat.gateways", "nat", "v2", "ListNatGateways", "nat_gateways", "DeleteNatGateway", "nat_gateway_id", pagination="marker", order=70),
    A("elb.loadbalancers", "elb", "v3", "ListLoadBalancers", "loadbalancers", "DeleteLoadBalancerCascade",
      {"loadbalancer_id": "$id", "body": {"loadbalancer": {"unbounded_pool": True, "public_ip": True}}},
      pagination="marker", order=70),
    A("vpcep.endpoints", "vpcep", "v1", "ListEndpoints", "endpoints", "DeleteEndpoint", "vpc_endpoint_id", order=70),
    A("cfw.firewalls", "cfw", "v1", "ListFirewallDetail", "data.records", "DeleteFirewall", {"resource_id": "$data.resource_id"},
      id_path="fw_instance_id", order=70, note="Protections/associations can block deletion; periodic billing via BSS."),
    A("er.attachments", "er", "v3", "ListVpcAttachments", "vpc_attachments", "DeleteVpcAttachment",
      {"er_id": "$parent_id", "vpc_attachment_id": "$id"}, parent="er.routers", parent_arg="er_id", pagination="marker", order=75),
    A("er.routers", "er", "v3", "ListEnterpriseRouters", "instances", "DeleteEnterpriseRouter", "er_id", pagination="marker", order=80,
      list_args={"owned_by_self": True}),
    A("eip.addresses", "eip", "v2", "ListPublicips", "publicips", "DeletePublicip", "publicip_id", pagination="marker", order=80),
    A("eip.shared_bandwidth", "eip", "v2", "ListBandwidths", "bandwidths", "DeleteSharedBandwidth", "bandwidth_id",
      list_args={"share_type": "WHOLE"}, pagination="marker", order=85),
    A("secmaster.workspaces", "secmaster", "v1", "ListWorkspaces", "workspaces", "DeleteWorkspace",
      {"workspace_id": "$id", "project_id": "$project_id", "permanent_delete": True},
      list_args={"project_id": "$project_id"}, order=85,
      note="Workspace deletion does not itself cancel a paid SecMaster subscription."),
    A("lts.streams", "lts", "v2", "ListLogStream", "log_streams", "DeleteLogStream",
      {"log_group_id": "$parent_id", "log_stream_id": "$id"}, id_path="log_stream_id",
      parent="lts.groups", parent_arg="log_group_id", name_path="log_stream_name", pagination="none", order=90),
    A("lts.groups", "lts", "v2", "ListLogGroups", "log_groups", "DeleteLogGroup", "log_group_id",
      id_path="log_group_id", name_path="log_group_name", pagination="none", order=95),
    A("smn.topics", "smn", "v2", "ListTopics", "topics", "DeleteTopic", "topic_urn",
      id_path="topic_urn", order=95),
    A("dns.public_zones", "dns", "v2", "ListPublicZones", "zones", "DeletePublicZone", "zone_id", order=95),
    A("dns.private_zones", "dns", "v2", "ListPrivateZones", "zones", "DeletePrivateZone", "zone_id", order=95),
    A("vpc.security_groups", "vpc", "v2", "ListSecurityGroups", "security_groups", "DeleteSecurityGroup", "security_group_id", pagination="marker", order=100),
    A("vpc.subnets", "vpc", "v2", "ListSubnets", "subnets", "DeleteSubnet",
      {"vpc_id": "$data.vpc_id", "subnet_id": "$id"}, pagination="marker", order=100),
    A("vpc.vpcs", "vpc", "v2", "ListVpcs", "vpcs", "DeleteVpc", "vpc_id", pagination="marker", order=110),
    A("hss.quotas", "hss", "v5", "ListQuotasDetail", "data_list", None, {},
      id_path="resource_id", order=200, note="Audit only: disable pay-per-use host protection and unsubscribe paid quotas in HSS/BSS."),
]
BY_KEY = {a.key: a for a in CATALOG}
# These services/types are deliberately NOT presented as fully supported.
KNOWN_GAPS = [
    "MaaS custom endpoints and API keys: official REST examples supplied separately; not integrated into cleanup.py",
    "CCI pods/namespaces and CCE Autopilot", "BMS/DeH/DSS", "classic SFS and SFS 3.0 outside CCE",
    "GaussDB NoSQL; GaussDB MySQL backups; RDS retained backups; database recycle bins and cross-region backups",
    "ModelArts legacy jobs, workflows, hyperclusters and new inference deployments",
    "DLI, DRS, DataArts, MRS, ROMA, APIG", "VPN, Direct Connect, global EIP, global accelerator, Cloud Connect",
    "ER non-VPC attachments, route tables and peering", "CDN/WAF/DBSS/DEW and security products beyond listed adapters",
    "DIS, SWR, SMS, AOM and services absent from the catalog", "Marketplace, support plans, reservations, savings plans, resource packages",
    "IAM users, credentials, agencies and account itself (intentionally retained)",
]

def serializable():
    return [asdict(a) for a in CATALOG]
