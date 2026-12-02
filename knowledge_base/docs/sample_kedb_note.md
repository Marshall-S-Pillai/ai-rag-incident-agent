# Sample KEDB Note: Disk Full on Kubernetes Nodes

## Symptoms
- Disk usage alerts above 90% from Dynatrace
- Pods being evicted
- Image pull failures
- Application logs stopped writing

## Root Cause
Container runtime logs and unused images were not cleaned. Log rotation was not configured on the node, and the disk filled up over several days of high traffic.

## Resolution Steps
1. SSH to the node and run `docker system prune -a` (or `crictl` equivalent).
2. Configure log rotation via DaemonSet or node-level logrotate.
3. Add a CronJob that periodically cleans unused images and volumes.
4. Set up proactive disk usage alerts at 70% and 85%.

## Tags
disk, kubernetes, logs, dynatrace, storage
