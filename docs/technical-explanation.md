# Technical Explanation: Flask Application on Kubernetes

## 1. Purpose

This document explains the technical concepts used in the Flask Application Deployment and Self-Healing on Kubernetes project.

It is intended as a reference for understanding the implementation, troubleshooting the environment and explaining the project during technical interviews.

## 2. Application and Containerization

### 2.1 What is Flask?

Flask is a lightweight Python web framework used to build web applications and HTTP APIs.

In this project, Flask provides three endpoints:

| Endpoint | Purpose |
|---|---|
| `/` | Returns application information |
| `/health` | Returns HTTP 200 when healthy |
| `/health-fail` | Returns HTTP 500 for failure simulation |

The application listens on:

- Host: `0.0.0.0`
- Port: `5000`

Binding to `0.0.0.0` allows the application to accept connections through the container's network interface.

### 2.2 What is Docker?

Docker is a platform for building and running containerized applications.

A container packages an application with its runtime dependencies so that it can run consistently across supported environments.

This project uses Docker to package the Flask application.

### 2.3 Docker image vs container

| Docker image | Docker container |
|---|---|
| Application package/template | Running or stopped instance of an image |
| Built using a Dockerfile | Created from an image |
| Can be stored in a registry | Runs as an isolated process |
| Immutable image layers | Has a writable container layer |

The image used in this project is:

```text
flask-k8s-demo:v2
```

### 2.4 Dockerfile explanation

```dockerfile
FROM python:3.13-slim

WORKDIR /app

COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

COPY app.py .

EXPOSE 5000

CMD ["python", "app.py"]
```

Instruction-by-instruction explanation:

| Instruction | Purpose |
|---|---|
| FROM | Selects the Python base image |
| WORKDIR | Sets the working directory inside the image |
| COPY requirements.txt | Copies the dependency file |
| RUN pip install | Installs the Python dependencies |
| COPY app.py | Copies the application source code |
| EXPOSE | Documents the application listening port |
| CMD | Defines the default container startup command |

`EXPOSE` documents the intended port; it does not independently publish the port on the host.

## 3. What is Kubernetes?

Kubernetes is a container orchestration platform.

It manages containerized workloads and provides capabilities such as:

- Deployment management.
- Desired replica management.
- Service discovery.
- Health checking.
- Container restart.
- Scaling.
- Rolling updates.
- Resource scheduling.

In this project, Kubernetes runs the Flask application using two replicas.

## 4. What is Kind?

Kind stands for Kubernetes IN Docker.

It creates Kubernetes clusters using Docker containers as Kubernetes nodes.

It is useful for local Kubernetes development, testing and learning without requiring a managed cloud Kubernetes service.

The cluster in this project is:

```text
Cluster name: devops-project
Kubernetes version: 1.34.0
Topology: Single control-plane node
```

Useful commands:

```bash
kind get clusters
kind get nodes --name devops-project
kubectl get nodes
```

## 5. Kubernetes Workload Hierarchy

The project uses a Deployment, ReplicaSet, Pod and container.

### 5.1 Pod

A Pod is the smallest deployable unit in Kubernetes.

A pod can contain one or more containers that share networking and may share storage volumes.

In this project, each application pod runs one Flask container.

### 5.2 ReplicaSet

A ReplicaSet maintains a specified number of matching pods.

For example, if the desired replica count is two and one pod is deleted, the ReplicaSet creates a replacement.

### 5.3 Deployment

A Deployment manages ReplicaSets and provides declarative application updates.

The project Deployment is:

```text
flask-k8s-deployment
```

It specifies:

```yaml
spec:
  replicas: 2
```

This means Kubernetes should maintain two matching pod replicas.

### 5.4 Relationship

```mermaid id="qv7a2m"
flowchart TD
    D["Deployment"]
    RS["ReplicaSet"]
    P1["Pod 1"]
    P2["Pod 2"]
    C1["Flask Container"]
    C2["Flask Container"]

    D --> RS
    RS --> P1
    RS --> P2
    P1 --> C1
    P2 --> C2
```

The Deployment does not directly create containers. It manages a ReplicaSet, which maintains Pods, and the Pods run containers.

## 6. Kubernetes Service

A Kubernetes Service provides a stable network endpoint for accessing a group of pods.

Pods are replaceable. Their IP addresses may change when they are recreated.

A Service avoids requiring clients to track individual pod IP addresses.

### Service configuration

```yaml
apiVersion: v1
kind: Service
metadata:
  name: flask-k8s-service

spec:
  type: NodePort
  selector:
    app: flask-k8s-demo

  ports:
    - protocol: TCP
      port: 5000
      targetPort: 5000
      nodePort: 30050
```

### Explanation

| Field | Meaning |
|---|---|
| type | Defines the Service exposure type |
| selector | Selects matching pods |
| port | Port exposed by the Service |
| targetPort | Port on the selected pod |
| nodePort | Port allocated on each Kubernetes node |

The Service selector matches the pod label:

```yaml
app: flask-k8s-demo
```

### Service types

| Service type | Purpose |
|---|---|
| ClusterIP | Internal cluster access; default type |
| NodePort | Exposes a Service on a port on each node |
| LoadBalancer | Integrates with a supported external load balancer |

This project uses NodePort and kubectl port-forward for local testing.

## 7. kubectl port-forward

The command used is:

```bash
kubectl port-forward service/flask-k8s-service 5000:5000
```

This forwards local port 5000 to Service port 5000.

It is useful for local development and testing.

Port-forward is not a production ingress or public load-balancing solution.

## 8. Kubernetes Health Probes

Kubernetes uses probes to determine application health.

This project uses HTTP GET probes.

### 8.1 Readiness probe

The readiness probe determines whether the application is ready to receive traffic.

Configuration:

```yaml
readinessProbe:
  httpGet:
    path: /health
    port: 5000
  initialDelaySeconds: 5
  periodSeconds: 5
```

When readiness succeeds, the pod can become Ready.

When readiness fails, the pod is removed from the ready endpoints of its Service.

A readiness failure alone does not restart the container.

### 8.2 Liveness probe

The liveness probe determines whether the container should continue running.

Configuration:

```yaml
livenessProbe:
  httpGet:
    path: /health
    port: 5000
  initialDelaySeconds: 15
  periodSeconds: 10
```

When the liveness probe fails repeatedly according to its failure threshold, kubelet restarts the container.

### 8.3 Readiness vs liveness

| Feature | Readiness | Liveness |
|---|---|---|
| Main purpose | Traffic eligibility | Container health |
| Failure result | Pod becomes NotReady | Container is restarted after threshold |
| Removes pod from ready Service endpoints | Yes | Not directly; readiness controls this |
| Restarts container by itself | No | Yes, after repeated failures |

### 8.4 Startup probe

A startup probe is useful for applications that need a longer initialization time.

It prevents readiness and liveness checks from interfering with the startup process until startup succeeds.

A startup probe is not configured in this project.

## 9. Kubernetes Self-Healing

Self-healing is the ability of Kubernetes controllers and node agents to take corrective action when actual workload state differs from the desired state.

This project demonstrates two different recovery behaviours.

### 9.1 Pod replacement after deletion

Initial state:

```text
Desired replicas: 2
Actual replicas: 2
```

After deleting one pod:

```text
Desired replicas: 2
Actual replicas: 1
```

The ReplicaSet detects the difference and creates a replacement pod.

After recovery:

```text
Desired replicas: 2
Actual replicas: 2
```

Commands:

```bash
kubectl get pods
kubectl delete pod <pod-name>
kubectl get pods -w
kubectl get deployments
```

### 9.2 Container restart after liveness failure

The `/health-fail` endpoint returns HTTP 500.

For the demonstration, the liveness probe is temporarily configured to use that endpoint.

The sequence is:

1. The kubelet performs the liveness HTTP check.
2. The application returns HTTP 500.
3. Repeated probe failures exceed the configured threshold.
4. The kubelet restarts the container.
5. The restart count increases.
6. The container starts again and health checks resume.

Useful commands:

```bash
kubectl get pods
kubectl describe pod <pod-name>
kubectl get events --sort-by=.metadata.creationTimestamp
```

The original liveness endpoint `/health` must be restored after testing.

### 9.3 Important distinction

Pod replacement and container restart are not the same operation.

- Pod replacement: the ReplicaSet creates a new pod to maintain the desired number of replicas.
- Container restart: kubelet restarts the container within the affected pod.

Both behaviours are demonstrated separately in this project.

## 10. Resource Requests and Limits

Kubernetes allows resource requirements to be specified for containers.

Project configuration:

```yaml
resources:
  requests:
    cpu: 100m
    memory: 96Mi
  limits:
    cpu: 300m
    memory: 192Mi
```

### Requests

Requests describe the resources Kubernetes uses when scheduling a pod.

The scheduler considers the requested resources when selecting a suitable node.

### Limits

Limits define resource consumption constraints.

- CPU limits are enforced through CPU throttling.
- Memory limits can result in an out-of-memory termination if the container exceeds its permitted memory.

### CPU units

`100m` means 100 millicores, or one tenth of a CPU core.

`300m` means three tenths of a CPU core.

### Memory units

`96Mi` means 96 mebibytes.

`192Mi` means 192 mebibytes.

These values are demonstration settings and should be adjusted based on actual workload measurements.

## 11. How the Image Gets into Kind

A locally built Docker image is not automatically available to every Kubernetes cluster.

Kind nodes run as containers and have their own container image availability.

This project uses:

```bash
docker build -t flask-k8s-demo:v2 .
kind load docker-image flask-k8s-demo:v2 --name devops-project
```

The second command loads the local image into the Kind cluster.

The Deployment uses:

```yaml
image: flask-k8s-demo:v2
imagePullPolicy: IfNotPresent
```

This allows Kubernetes to use the image already present on the node rather than requiring a registry pull.

## 12. Kubernetes Labels and Selectors

Labels are key-value pairs attached to Kubernetes resources.

The application pods use:

```yaml
labels:
  app: flask-k8s-demo
```

The Service uses a matching selector:

```yaml
selector:
  app: flask-k8s-demo
```

The matching label-selector relationship allows the Service to discover the application pods.

Check labels:

```bash
kubectl get pods --show-labels
```

Check Service endpoints:

```bash
kubectl get endpoints flask-k8s-service
```

## 13. Kubernetes Declarative Management

The project uses YAML manifests to define the desired state.

For example:

```bash
kubectl apply -f deployment.yaml
kubectl apply -f service.yaml
```

Kubernetes compares the declared configuration with the current state and reconciles resources accordingly.

This is different from manually starting individual containers and managing their lifecycle separately.

## 14. Important Diagnostic Commands

### Pods

```bash
kubectl get pods
kubectl get pods -o wide
kubectl describe pod <pod-name>
```

### Deployments and ReplicaSets

```bash
kubectl get deployments
kubectl describe deployment flask-k8s-deployment
kubectl get replicasets
```

### Services

```bash
kubectl get services
kubectl describe service flask-k8s-service
kubectl get endpoints flask-k8s-service
```

### Logs and events

```bash
kubectl logs <pod-name>
kubectl logs <pod-name> --previous
kubectl get events --sort-by=.metadata.creationTimestamp
```

### Rollout

```bash
kubectl rollout status deployment/flask-k8s-deployment
kubectl rollout history deployment/flask-k8s-deployment
```

## 15. Technical Limitations

This project does not currently include:

- Multi-node high availability.
- External image registry.
- CI/CD automation.
- Ingress controller.
- Persistent application storage.
- Centralized logging.
- Prometheus monitoring.
- Production security hardening.

It demonstrates fundamental Kubernetes concepts in a local Kind environment.

## 16. Interview Summary

A concise technical explanation:

"I developed a Python Flask application and containerized it using Docker. I created a local Kubernetes cluster using Kind and deployed the application through a Kubernetes Deployment with two replicas. I exposed the application through a NodePort Service and configured readiness and liveness probes.

I demonstrated Kubernetes self-healing by deleting a pod and observing the ReplicaSet create a replacement. I also simulated an application health failure and verified that kubelet restarted the container after repeated liveness probe failures.

This project helped me understand containerization, declarative deployments, service discovery, health monitoring, resource management and Kubernetes recovery behaviour."
