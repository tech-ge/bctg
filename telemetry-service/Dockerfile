FROM golang:1.22-alpine AS builder
WORKDIR /src
COPY go.mod ./
COPY . .
RUN CGO_ENABLED=0 go build -o /telemetry ./cmd/server

FROM alpine:3.20
WORKDIR /app
COPY --from=builder /telemetry .
EXPOSE 8080
CMD ["./telemetry"]
