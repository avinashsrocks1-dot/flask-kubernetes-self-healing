# Architecture and System Design

## 1. Document Purpose

This document describes the architecture of the Flask Application Deployment and Self-Healing on Kubernetes project.

It explains the infrastructure, application components, Kubernetes resources, communication flow, health monitoring and recovery mechanisms.

The implementation uses Docker Engine, Kind, Kubernetes, Flask and Ubuntu running through WSL2.

## 2. Architecture Overview

The solution follows a containerized application deployment model.

A Python Flask application is packaged into a Docker image. The image is loaded into a local Kind cluster and deployed through a Kubernetes Deployment.

The Deployment maintains two application replicas. A Kubernetes Service provides a stable endpoint for accessing the pods.

Kubernetes health probes monitor the application, while the Deployment controller and kubelet provide different recovery mechanisms.

## 3. Infrastructure Architecture

### Host environment

| Component | Configuration |
|---|---|
| Host operating system | Windows 10 |
| Linux environment | Ubuntu 24.04 |
| Virtualization | WSL2 |
| Container runtime | Docker Engine |
| Kubernetes environment | Kind |
| Kubernetes version | 1.34 |
| Cluster name | devops-project |
| Cluster topology | Single-node Kind cluster |

### Infrastructure flow

```mermaid
flowchart TB
    WIN["Windows 10 Host"]
    WSL["WSL2"]
    UB["Ubuntu 24.04"]
    DE["Docker Engine"]
    KIND["Kind Kubernetes Cluster"]
    NODE["Kubernetes Control Plane Node"]
    PODS["Flask Application Pods"]

    WIN --> WSL
    WSL --> UB
    UB --> DE
    DE --> KIND
    KIND --> NODE
    NODE --> PODS
```

Kind runs Kubernetes nodes as containers using Docker. In this project, the cluster has one control-plane node, which also hosts the application workloads.

## 4. Application Architecture

The application is developed using Python and Flask.

### Application components

| Component | Responsibility |
|---|---|
| app.py | Defines Flask routes and application behaviour |
| requirements.txt | Specifies Python dependencies |
| Dockerfile | Defines how the application image is built |
| Docker image | Packages the application and its runtime dependencies |

### Application endpoints

| Endpoint | Function |
|---|---|
| `/` | Returns application information |
| `/health` | Returns HTTP 200 when the application responds successfully |
| `/health-fail` | Returns HTTP 500 for controlled failure testing |

The failure endpoint is included for demonstrating liveness probe behaviour. It is not the normal production health endpoint.

## 5. Container Architecture

The Dockerfile uses the Python 3.13 slim base image.

The image build process:

1. Selects the Python base image.
2. Sets `/app` as the working directory.
3. Copies requirements.txt.
4. Installs Python dependencies.
5. Copies app.py.
6. Exposes container port 5000.
7. Starts the Flask application.

### Image details

| Property | Value |
|---|---|
| Image name | flask-k8s-demo |
| Image tag | v2 |
| Container port | 5000 |
| Image pull policy | IfNotPresent |

The image is loaded into Kind using:

```bash
kind load docker-image flask-k8s-demo:v2 --name devops-project
```

This makes the locally built image available to the Kubernetes node without requiring an external container registry.

## 6. Kubernetes Architecture

The application uses three main Kubernetes resource types.

### 6.1 Deployment

Resource name: `flask-k8s-deployment`

The Deployment defines the desired application state.

Configuration:

- Two desired replicas.
- Container name: flask-container.
- Image: flask-k8s-demo:v2.
- Container port: 5000.
- Readiness probe and liveness probe.
- CPU and memory requests and limits.

The Deployment manages a ReplicaSet. The ReplicaSet ensures that the desired number of pods exists.

### 6.2 ReplicaSet

The ReplicaSet maintains the required number of matching pods.

When a pod is deleted or becomes unavailable, the ReplicaSet works to restore the desired replica count.

The Deployment manages the ReplicaSet and provides declarative application updates.

### 6.3 Pods

Each application pod runs the Flask container.

The two replicas provide multiple application instances. The Service selects eligible pods through their labels.

Both pods use the label:

```yaml
app: flask-k8s-demo
```

## 7. Service and Network Architecture

Resource name: `flask-k8s-service`

Service type: NodePort

| Port setting | Value |
|---|---:|
| Service port | 5000 |
| Target port | 5000 |
| NodePort | 30050 |

The Service selects pods using the application label.

### Request flow

```mermaid
flowchart TD
    USER["User"]
    CURL["curl request"]
    PF["kubectl port-forward"]
    SVC["flask-k8s-service"]
    EP["Service Endpoints"]
    P1["Flask Pod 1"]
    P2["Flask Pod 2"]
    APP["Flask Application"]

    USER --> CURL
    CURL --> PF
    PF --> SVC
    SVC --> EP
    EP --> P1
    EP --> P2
    P1 --> APP
    P2 --> APP
```

The project accesses the application through:

```bash
kubectl port-forward service/flask-k8s-service 5000:5000
```

This forwards local port 5000 to the Service port 5000.

The Service also has NodePort 30050 configured. However, because this is a Kind cluster, direct host access through that port depends on the Kind node port mappings. Port-forward is the tested access method in this project.

## 8. Health Monitoring Architecture

The application uses two Kubernetes HTTP probes.

### Readiness probe

Endpoint: `/health`

Configuration:

- Initial delay: 5 seconds.
- Period: 5 seconds.

Purpose:

Determines whether the application is ready to receive traffic.

When readiness fails, the pod is marked NotReady and is excluded from the Service's ready endpoints.

A readiness failure does not itself restart the container.

### Liveness probe

Endpoint: `/health`

Configuration:

- Initial delay: 15 seconds.
- Period: 10 seconds.

Purpose:

Determines whether the container should continue running.

When the liveness probe repeatedly fails according to the configured failure threshold, kubelet restarts the affected container.

### Probe flow

```mermaid
flowchart TD
    START["Application Container Running"]
    READY["Readiness Probe: GET /health"]
    LIVE["Liveness Probe: GET /health"]
    OK{"Probe successful?"}
    TRAFFIC["Pod remains eligible for Service traffic"]
    NOTREADY["Pod marked NotReady"]
    RESTART["Kubelet restarts container"]

    START --> READY
    READY --> OK
    OK -->|Yes| TRAFFIC
    OK -->|No| NOTREADY
    START --> LIVE
    LIVE --> OK2{"Liveness successful?"}
    OK2 -->|Yes| START
    OK2 -->|No, repeated failures| RESTART
    RESTART --> START
```

Readiness and liveness have separate responsibilities. They should not be treated as interchangeable.

## 9. Self-Healing Architecture

This project demonstrates two distinct Kubernetes recovery mechanisms.

### 9.1 Pod replacement

The desired replica count is two.

When one pod is manually deleted:

1. The Kubernetes API records the pod deletion.
2. The ReplicaSet observes that fewer than two matching pods exist.
3. The ReplicaSet creates a replacement pod.
4. The replacement pod starts the Flask container.
5. The pod becomes Ready after its readiness probe succeeds.
6. The Deployment returns to its desired state.

### 9.2 Container restart

When the liveness probe repeatedly receives HTTP 500 from `/health-fail`:

1. The kubelet detects repeated liveness probe failures.
2. The container is restarted.
3. The restart count increases.
4. Kubernetes continues monitoring the container.

The liveness failure demonstration is performed by temporarily changing the liveness probe path. The original `/health` configuration is restored after testing.

### Self-healing flow

```mermaid
flowchart TD
    A["Application Running"]
    B{"Failure scenario?"}
    C["Pod manually deleted"]
    D["Liveness probe repeatedly fails"]
    E["ReplicaSet detects fewer than 2 pods"]
    F["Replacement pod created"]
    G["Kubelet restarts container"]
    H["Application becomes healthy"]
    I["Two Ready replicas restored"]

    A --> B
    B -->|Pod deletion| C
    B -->|Application health failure| D
    C --> E
    E --> F
    F --> H
    D --> G
    G --> H
    H --> I
```

## 10. Resource Management

The application container defines resource requests and limits.

| Resource | Request | Limit |
|---|---:|---:|
| CPU | 100m | 300m |
| Memory | 96Mi | 192Mi |

Requests are used by Kubernetes during scheduling.

Limits define the maximum CPU and memory resources available to the container.

These values are configured for a lightweight demonstration workload, not as production sizing recommendations.

## 11. Architecture Boundaries and Limitations

The current implementation has the following limitations:

1. The Kind cluster has a single node.
2. There is no external container registry.
3. The deployment is applied manually.
4. No CI/CD pipeline is configured.
5. No centralized logging system is configured.
6. No Prometheus or Grafana monitoring is configured.
7. There is no external production ingress or load balancer.
8. Application data is not persisted to a database.
9. The health checks are basic HTTP checks.

The two application replicas demonstrate workload redundancy, but they do not provide node-level high availability because both run on the same Kubernetes node.

## 12. Potential Architecture Improvements

Future versions could introduce:

- GitHub Actions for automated CI/CD.
- Container registry integration.
- Helm for package management.
- Prometheus and Grafana for metrics.
- Centralized logging.
- Ingress configuration.
- Multiple Kubernetes worker nodes.
- Deployment to AWS EKS or Azure AKS.
- Automated tests and image security scanning.

## 13. Summary

The architecture demonstrates the complete flow from a Python application to a Docker image and a Kubernetes-managed workload.

The Deployment maintains the desired number of replicas, the Service provides stable access, readiness probes control traffic eligibility, and liveness probes enable container restart after repeated health failures.

The project provides a practical foundation for learning containerization, Kubernetes orchestration, health monitoring and self-healing.
