import pika
import os
import json
import time
import sys

def callback(ch, method, properties, body):
    try:
        # Decode the JSON message from the Borrow Service
        message = json.loads(body)
        event = message.get("event")
        
        if event == "book_borrowed":
            user_id = message.get("user_id")
            book_title = message.get("book_title")
            
            # Simulate a time-consuming background job (like sending an email)
            print(f"[*] Processing background job: Sending due-date email to User {user_id} for book '{book_title}'...")
            time.sleep(2) # Fake processing time
            print(f"[+] Email sent successfully to User {user_id}!")
        
        # Tell RabbitMQ the job is officially done
        ch.basic_ack(delivery_tag=method.delivery_tag)
        
    except Exception as e:
        print(f"[!] Error processing message: {e}")

def main():
    print("[*] Worker Service booting up, waiting for RabbitMQ...")
    # Add a small delay to ensure RabbitMQ is fully online before connecting
    time.sleep(10)
    
    credentials = pika.PlainCredentials(
        os.environ.get("RABBITMQ_DEFAULT_USER", "libqueueadmin"),
        os.environ.get("RABBITMQ_DEFAULT_PASS", "super_secure_queue_password_123")
    )
    
    connection = pika.BlockingConnection(
        pika.ConnectionParameters(host='rabbitmq', credentials=credentials)
    )
    channel = connection.channel()
    
    # Ensure the queue exists
    channel.queue_declare(queue='notification_queue', durable=True)
    
    # Only fetch one message at a time
    channel.basic_qos(prefetch_count=1)
    channel.basic_consume(queue='notification_queue', on_message_callback=callback)
    
    print(' [*] Worker Service is now connected and waiting for messages. To exit press CTRL+C')
    channel.start_consuming()

if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print('Interrupted')
        sys.exit(0)
    except Exception as e:
        print(f"Worker crashed: {e}")