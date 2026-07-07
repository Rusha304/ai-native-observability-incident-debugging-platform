// Package config loads service configuration from the environment, using the
// same variable names as the shared Python settings where they overlap.
package config

import (
	"os"
	"strconv"
)

type Config struct {
	ServiceName      string
	GRPCPort         int
	HTTPPort         int
	KafkaBrokers     string
	TelemetryEnabled bool
}

func Load() Config {
	return Config{
		ServiceName:      getStr("PAYMENT_SERVICE_NAME", "payment-service"),
		GRPCPort:         getInt("PAYMENT_GRPC_PORT", 50051),
		HTTPPort:         getInt("PAYMENT_SERVICE_PORT", 8002),
		KafkaBrokers:     getStr("REDPANDA_BOOTSTRAP_SERVERS", "localhost:9092"),
		TelemetryEnabled: getBool("PAYMENT_TELEMETRY_ENABLED", true),
	}
}

func getStr(key, fallback string) string {
	if v := os.Getenv(key); v != "" {
		return v
	}
	return fallback
}

func getInt(key string, fallback int) int {
	if v := os.Getenv(key); v != "" {
		if n, err := strconv.Atoi(v); err == nil {
			return n
		}
	}
	return fallback
}

func getBool(key string, fallback bool) bool {
	if v := os.Getenv(key); v != "" {
		if b, err := strconv.ParseBool(v); err == nil {
			return b
		}
	}
	return fallback
}
