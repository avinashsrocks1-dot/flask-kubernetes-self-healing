# Interview Presentation: Flask Application Deployment and Self-Healing on Kubernetes

## 1. Project Summary

**Project title:** Flask Application Deployment and Self-Healing on Kubernetes

**Objective:** Package a small Flask application into a Docker image, deploy it to a local Kubernetes cluster, expose it through a Service, and demonstrate Kubernetes recovery behaviour.

**Environment:** Windows 10, Ubuntu 24.04.5 on WSL 2, Docker Engine 29.1.3, Kind 0.30.0 and kubectl 1.34.13.

**Workload:** Flask application, image `flask-k8s-demo:v2`, Deployment `flask-k8s-deployment`, two replicas, Service `flask-k8s-service`.

## 2. 30-Second Project Explanation

“I built a hands-on Kubernetes portfolio project using a Python Flask application. I containerized the application with Docker, created a local Kubernetes cluster using Kind, and deployed it with a Kubernetes Deployment configured for two replicas. I exposed it through a Service and configured readiness and liveness probes. I then tested Kubernetes recovery by deleting a Pod and observing its replacement, and by making the liveness probe fail to observe a container restart. This helped me understand Kubernetes desired-state management, health checks and basic troubleshooting.”

## 3. Two-Minute Project Explanation

“The application is a small Flask service with a home endpoint, a health endpoint and a controlled failure endpoint. I packaged it into a Docker image tagged `flask-k8s-demo:v2`.

I created a local Kubernetes cluster using Kind. Since Kind nodes run as containers, I explicitly loaded the locally built application image into the Kind cluster. I then deployed the workload using a Kubernetes Deployment with two replicas.

A Kubernetes Service selects the application Pods using the label `app=flask-k8s-demo`. The Service exposes port 5000 and is configured as NodePort 30050. For the host-side access test, I used `kubectl port-forward` to reach the Service locally.

I configured a readiness probe and a liveness probe against `/health`. The readiness probe indicates whether a Pod should receive Service traffic. The liveness probe detects repeated application health-check failures and causes Kubernetes to restart the affected container.

I demonstrated two different recovery behaviours. First, I manually deleted one Pod and observed the ReplicaSet create a replacement to restore the desired replica count. Second, I temporarily changed the liveness path to an endpoint returning HTTP 500, observed container restarts, and restored the original `/health` path.

This is a local portfolio project focused on core Kubernetes concepts. It is not a production cloud deployment and does not include CI/CD or a monitoring stack.”

## 4. Architecture Walkthrough

The request and control flow is:

1. Flask application runs inside a container.
2. Docker image is loaded into the Kind node.
3. Kubernetes Deployment declares two desired replicas.
4. ReplicaSet maintains the requested Pod count.
5. Service selects Pods using their application label.
6. Readiness probes determine whether Pods are ready for Service traffic.
7. Liveness probes detect repeated health-check failures and trigger container restarts.
8. `kubectl port-forward` provides the verified local access path used in this project.

Refer to `../diagrams/architecture.mmd` for the architecture diagram.

## 5. What I Implemented and Tested

| Area | Implementation / evidence |
|---|---|
| Application | Flask app with `/`, `/health` and `/health-fail` |
| Containerization | Dockerfile and image `flask-k8s-demo:v2` |
| Local cluster | Kind cluster `devops-project` |
| Workload management | Deployment with two replicas |
| Pod management | ReplicaSet maintains desired replica count |
| Networking | NodePort Service; local test via port-forward |
| Health checks | Readiness and liveness probes |
| Recovery test 1 | Manual Pod deletion followed by replacement |
| Recovery test 2 | Liveness failure followed by container restart |
| Troubleshooting | kubectl get, describe, logs and events |

## 6. Important Technical Concepts to Explain

### Deployment vs ReplicaSet

A Deployment manages application rollout and desired state. It creates and manages ReplicaSets. A ReplicaSet ensures that the desired number of matching Pods exists.

### Pod replacement vs container restart

When a Pod is deleted, the ReplicaSet creates a replacement Pod. When a liveness probe repeatedly fails, the kubelet restarts the affected container within its Pod. These are different recovery actions.

### Readiness vs liveness

Readiness indicates whether a container is ready to receive traffic. A failed readiness probe removes the Pod from ready Service endpoints; it does not by itself restart the container.

Liveness indicates whether the container should be restarted. Repeated liveness failures cause Kubernetes to restart the container.

### Why use a Service?

Pod IP addresses can change when Pods are replaced. A Service provides a stable virtual endpoint and selects backend Pods using labels.

### Why load the image into Kind?

Kind runs Kubernetes nodes as containers. A local image in Docker is not automatically present in the Kind node's image store. `kind load docker-image` makes the image available to the cluster.

### Why use port-forward?

The Service is configured as NodePort, but the host-side access method verified in this project is `kubectl port-forward`. Kind NodePort access from the Windows host would require appropriate host port mapping.

## 7. Interview Questions and Suggested Answers

### Q1. Why did you use Kubernetes for this project?

To learn how Kubernetes manages desired state, schedules workloads, exposes applications and responds to health-check failures.

### Q2. What happens when you delete a Pod managed by a Deployment?

The ReplicaSet detects that the actual Pod count is below the desired count and creates a replacement Pod.

### Q3. Does deleting a Pod prove that the liveness probe works?

No. It demonstrates ReplicaSet reconciliation and Pod replacement. Liveness-probe recovery is a separate test in which repeated probe failures cause the container to restart.

### Q4. What is the difference between readiness and liveness probes?

Readiness controls whether a Pod is considered ready to receive traffic. Liveness determines whether a container should be restarted after repeated health-check failures.

### Q5. What happens if readiness fails?

The Pod is not considered Ready and is excluded from ready Service endpoints. The container is not restarted solely because readiness fails.

### Q6. What happens if liveness fails repeatedly?

Kubernetes restarts the affected container. The restart count can be inspected with `kubectl get pods` and details with `kubectl describe pod`.

### Q7. Why did you use two replicas?

Two replicas demonstrate that a workload can maintain multiple application instances and that a replacement can be created when one Pod is removed.

### Q8. What is the role of the Service selector?

It matches the Service to Pods carrying the corresponding labels. In this project, the selector is `app=flask-k8s-demo`.

### Q9. Why was the image loaded into Kind?

The image was built locally and was not automatically available inside the Kind node. Loading it allows Kubernetes to start the container without requiring a remote image registry.

### Q10. What is the difference between NodePort and port-forward?

NodePort exposes a Service on a port of the Kubernetes nodes. Port-forward creates a temporary local forwarding connection to a Kubernetes resource. This project verified access through port-forward; host access through NodePort was not established.

### Q11. What are resource requests and limits?

Requests are used by the scheduler when placing Pods. Limits define the maximum resource usage allowed for a container, subject to Kubernetes resource behaviour.

### Q12. How would you troubleshoot a Pod that is not starting?

I would inspect `kubectl get pods`, then `kubectl describe pod`, review events, and check container logs. I would investigate image availability, scheduling constraints, application startup errors and probe configuration.

### Q13. Is this deployed to EKS, AKS or GKE?

No. It is deployed to a local Kubernetes cluster using Kind. A managed cloud Kubernetes deployment is a possible future enhancement.

### Q14. Does this project have a CI/CD pipeline?

No. The current scope covers manual image build, image loading and Kubernetes deployment. CI/CD is a planned enhancement, not an implemented feature.

### Q15. Is this production-ready?

No. It is a learning and portfolio project demonstrating core container and Kubernetes concepts. It does not include production monitoring, centralized logging, CI/CD, persistent data services or a managed cloud cluster.

## 8. Honest Project Boundaries

Be precise about what this project demonstrates.

You can say:

- “I built and tested a local Kubernetes deployment.”
- “I configured two replicas, a Service and health probes.”
- “I observed Pod replacement after deletion.”
- “I observed container restarts after liveness-probe failures.”
- “I used kubectl to inspect resources, events and logs.”

Do not claim that this project includes:

- Production EKS, AKS or GKE operations.
- A production CI/CD pipeline.
- Prometheus, Grafana or centralized logging.
- Multi-node cluster operations.
- Production incident response or high availability across zones.

## 9. Future Enhancements

A realistic next phase could include:

1. GitHub Actions for automated testing and image building.
2. A remote container registry with versioned image tags.
3. Deployment to a managed Kubernetes service.
4. Prometheus and Grafana for metrics and dashboards.
5. Centralized log collection and alerting.
6. Helm charts for reusable deployment configuration.
7. Container and manifest security scanning.

## 10. Closing Statement

“This project gave me practical experience with containerizing an application, deploying it to Kubernetes, configuring health probes, understanding Service discovery and validating recovery behaviour. I also documented the implementation and troubleshooting steps so that the deployment can be reproduced and explained.”
