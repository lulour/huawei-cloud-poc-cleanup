# Operações para revisão de permissões

Este mapa lista operações do código, não ações IAM. Consulte a documentação de autorização do serviço para mapear cada operação a políticas/roles e ao escopo regional/global adequado. Nenhuma política IAM ampla é aplicada automaticamente.

| Grupo | Operações SDK declaradas |
| --- | --- |
| as.v1 | DeleteScalingGroup, ListScalingGroups |
| cbr.v1 | DeleteBackup, DeleteVault, ListBackups, ListVault |
| cce.v3 | DeleteCluster, ListClusters |
| cfw.v1 | DeleteFirewall, ListFirewallDetail |
| css.v1 | DeleteCluster, ListClustersDetails |
| dcs.v2 | DeleteSingleInstance, ListInstances |
| ddm.v1 | DeleteBackup, DeleteInstance, ListBackups, ListInstances |
| dds.v3 | DeleteInstance, DeleteManualBackup, ListBackups, ListInstances |
| dns.v2 | DeletePrivateZone, DeletePublicZone, ListPrivateZones, ListPublicZones |
| dws.v2 | DeleteCluster, DeleteSnapshot, ListClusters, ListSnapshots |
| ecs.v2 | DeleteServers, ListServersDetails |
| eip.v2 | DeletePublicip, DeleteSharedBandwidth, ListBandwidths, ListPublicips |
| elb.v3 | DeleteLoadBalancerCascade, ListLoadBalancers |
| er.v3 | DeleteEnterpriseRouter, DeleteVpcAttachment, ListEnterpriseRouters, ListVpcAttachments |
| evs.v2 | DeleteSnapshot, DeleteVolume, ListSnapshots, ListVolumes |
| functiongraph.v2 | DeleteFunction, ListFunctions |
| gaussdb.v3 | DeleteGaussMySqlInstance, ListGaussMySqlInstances |
| gaussdbforopengauss.v3 | DeleteInstance, DeleteManualBackup, ListBackups, ListInstances |
| hss.v5 | ListQuotasDetail |
| ims.v2 | GlanceDeleteImage, ListImages |
| kafka.v2 | DeleteInstance, ListInstances |
| lts.v2 | DeleteLogGroup, DeleteLogStream, ListLogGroups, ListLogStream |
| modelarts.v1 | BatchDeleteInferServices, DeleteNotebook, DeletePool, DeleteTrainingJob, ListInferServices, ListNotebooks, ListPools, ListTrainingJobs, StopInferService, StopNotebook, StopTrainingJob |
| nat.v2 | DeleteNatGateway, DeleteNatGatewayDnatRule, DeleteNatGatewaySnatRule, ListNatGatewayDnatRules, ListNatGatewaySnatRules, ListNatGateways |
| rabbitmq.v2 | DeleteInstance, ListInstancesDetails |
| rds.v3 | DeleteInstance, DeleteManualBackup, ListBackups, ListInstances |
| rocketmq.v2 | DeleteInstance, ListInstances |
| secmaster.v1 | DeleteWorkspace, ListWorkspaces |
| sfsturbo.v1 | DeleteShare, ListShares |
| smn.v2 | DeleteTopic, ListTopics |
| vpc.v2 | DeleteSecurityGroup, DeleteSubnet, DeleteVpc, ListSecurityGroups, ListSubnets, ListVpcs |
| vpcep.v1 | DeleteEndpoint, ListEndpoints |

## Consultas globais e OBS

- IAM: KeystoneListAuthDomains, KeystoneListRegions, KeystoneListProjects.
- Config/RMS: ListAllResources.
- BSS internacional: ListCustomerselfResourceRecords e ListPayPerUseCustomerResources; CancelAutoRenewalResources ou CancelResourcesSubscription conforme subscription_action.
- OBS: listBuckets, getBucketLocation, listVersions, listMultipartUploads, listObjects; abortMultipartUpload, deleteObjects e deleteBucket em apply.

O inventário não altera recursos. Em apply, o CCE pode solicitar cascatas sobre filhos; as permissões desses serviços também podem ser necessárias. Veja os parâmetros de cada ação em coverage.csv. HSS possui apenas inventário de cotas neste catálogo.
