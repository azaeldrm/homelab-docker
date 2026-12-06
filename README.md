# homelab

Docker Compose stacks for the services I self-host. Each top-level directory with a `docker-compose.yml` is one service.

```bash
ls */docker-compose.yml    # see what's here
```

## Usage

```bash
cp <service>/.env.example <service>/.env    # if the service has one, then fill it in

./manage-container.sh <service> u [flags]   # start
./manage-container.sh <service> r [flags]   # restart, applying .env changes
./manage-container.sh <service> d           # stop
```

Flags: `p` pulls fresh images, `b` builds, `pb` does both.

Create any network a service declares as `external` before starting it:

```bash
docker network create <network>
```
