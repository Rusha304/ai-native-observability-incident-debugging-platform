// payment-service-go: Go rewrite of the Python payment service.
//
// Internal payment processing moved to gRPC (see proto/payment/v1); the
// small HTTP server keeps /health, /metrics, and the failure-injection
// admin endpoints compatible with the existing scripts and dashboards.
package main

import (
	"context"
	"fmt"
	"log"
	"net"
	"net/http"
	"os"
	"os/signal"
	"syscall"
	"time"

	"google.golang.org/grpc"

	paymentv1 "github.com/Rusha304/ai-native-observability-incident-debugging-platform/services/payment-service-go/gen/payment/v1"
	"github.com/Rusha304/ai-native-observability-incident-debugging-platform/services/payment-service-go/internal/admin"
	"github.com/Rusha304/ai-native-observability-incident-debugging-platform/services/payment-service-go/internal/config"
	"github.com/Rusha304/ai-native-observability-incident-debugging-platform/services/payment-service-go/internal/failure"
	"github.com/Rusha304/ai-native-observability-incident-debugging-platform/services/payment-service-go/internal/server"
	"github.com/Rusha304/ai-native-observability-incident-debugging-platform/services/payment-service-go/internal/telemetry"
)

func main() {
	cfg := config.Load()

	publisher, err := telemetry.NewPublisher(cfg.KafkaBrokers, cfg.TelemetryEnabled)
	if err != nil {
		log.Printf("telemetry disabled, could not reach broker at %s: %v", cfg.KafkaBrokers, err)
		publisher, _ = telemetry.NewPublisher("", false)
	}

	state := failure.NewState()
	svc := server.New(cfg.ServiceName, state, publisher)

	grpcServer := grpc.NewServer(
		grpc.UnaryInterceptor(server.TelemetryUnaryInterceptor(cfg.ServiceName, publisher)),
	)
	paymentv1.RegisterPaymentServiceServer(grpcServer, svc)

	grpcAddr := fmt.Sprintf(":%d", cfg.GRPCPort)
	listener, err := net.Listen("tcp", grpcAddr)
	if err != nil {
		log.Fatalf("failed to listen on %s: %v", grpcAddr, err)
	}

	httpAddr := fmt.Sprintf(":%d", cfg.HTTPPort)
	httpServer := &http.Server{
		Addr:              httpAddr,
		Handler:           admin.NewMux(cfg.ServiceName, state),
		ReadHeaderTimeout: 5 * time.Second,
	}

	go func() {
		log.Printf("%s: gRPC listening on %s", cfg.ServiceName, grpcAddr)
		if err := grpcServer.Serve(listener); err != nil {
			log.Fatalf("gRPC server error: %v", err)
		}
	}()

	go func() {
		log.Printf("%s: HTTP admin/metrics listening on %s", cfg.ServiceName, httpAddr)
		if err := httpServer.ListenAndServe(); err != nil && err != http.ErrServerClosed {
			log.Fatalf("HTTP server error: %v", err)
		}
	}()

	stop := make(chan os.Signal, 1)
	signal.Notify(stop, syscall.SIGINT, syscall.SIGTERM)
	<-stop

	log.Println("shutting down...")
	ctx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
	defer cancel()
	grpcServer.GracefulStop()
	_ = httpServer.Shutdown(ctx)
	publisher.Close(ctx)
}
