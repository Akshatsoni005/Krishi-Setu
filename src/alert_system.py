"""
Alert System Module
Handles notifications via email and SMS for crop stress warnings
"""

import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime
import sys

sys.path.insert(0, '../config')
from config import (
    ALERT_THRESHOLD, ALERT_EMAIL_ENABLED, ALERT_SMS_ENABLED,
    SMTP_SERVER, SMTP_PORT, SENDER_EMAIL, SENDER_PASSWORD,
    SMS_API_KEY, SMS_PHONE_NUMBER, STRESS_LABELS
)


class AlertSystem:
    """System for sending alerts to farmers and stakeholders"""
    
    def __init__(self):
        """Initialize alert system"""
        self.alert_history = []
    
    def evaluate_stress_level(self, ndre_value, ndvi_value):
        """
        Evaluate stress level based on spectral indices
        
        Args:
            ndre_value (float): Normalized Difference Red Edge value
            ndvi_value (float): Normalized Difference Vegetation Index value
            
        Returns:
            str: Stress level ('Healthy', 'Mild Stress', 'Critical Stress')
        """
        if ndre_value > 0.4 and ndvi_value > 0.6:
            return 'Healthy'
        elif ndre_value > 0.3 and ndvi_value > 0.4:
            return 'Mild Stress'
        else:
            return 'Critical Stress'
    
    def should_trigger_alert(self, stress_level):
        """
        Determine if alert should be triggered
        
        Args:
            stress_level (str): Current stress level
            
        Returns:
            bool: Whether to trigger alert
        """
        return stress_level in ['Mild Stress', 'Critical Stress']
    
    def create_email_alert(self, recipient_email, farm_name, district, stress_level, indices):
        """
        Create alert email content
        
        Args:
            recipient_email (str): Recipient email address
            farm_name (str): Name of the farm
            district (str): District name
            stress_level (str): Current stress level
            indices (dict): Dictionary with NDVI, NDRE values
            
        Returns:
            tuple: (subject, body)
        """
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        # Determine urgency
        urgency_level = "🔴 CRITICAL" if stress_level == "Critical Stress" else "🟡 WARNING"
        
        subject = f"{urgency_level} - Crop Stress Alert for {farm_name}"
        
        body = f"""
        <html>
            <body style="font-family: Arial, sans-serif;">
                <div style="background-color: #f0f0f0; padding: 20px; border-radius: 10px;">
                    <h2 style="color: #d32f2f;">Crop Stress Alert</h2>
                    
                    <p><strong>Alert Time:</strong> {timestamp}</p>
                    
                    <div style="background-color: #fff; padding: 15px; border-left: 4px solid #d32f2f; margin: 15px 0;">
                        <h3 style="margin-top: 0;">Stress Status: {stress_level}</h3>
                        <p><strong>Farm Name:</strong> {farm_name}</p>
                        <p><strong>District:</strong> {district}</p>
                    </div>
                    
                    <div style="background-color: #fff; padding: 15px; margin: 15px 0;">
                        <h4>Spectral Index Values</h4>
                        <table style="width: 100%; border-collapse: collapse;">
                            <tr style="border-bottom: 1px solid #ddd;">
                                <td style="padding: 8px;"><strong>Index</strong></td>
                                <td style="padding: 8px;"><strong>Value</strong></td>
                                <td style="padding: 8px;"><strong>Status</strong></td>
                            </tr>
                            <tr style="border-bottom: 1px solid #ddd;">
                                <td style="padding: 8px;">NDVI</td>
                                <td style="padding: 8px;">{indices.get('NDVI', 'N/A'):.4f}</td>
                                <td style="padding: 8px;">{'✓ Good' if indices.get('NDVI', 0) > 0.6 else '⚠ Low'}</td>
                            </tr>
                            <tr style="border-bottom: 1px solid #ddd;">
                                <td style="padding: 8px;">NDRE</td>
                                <td style="padding: 8px;">{indices.get('NDRE', 'N/A'):.4f}</td>
                                <td style="padding: 8px;">{'✓ Good' if indices.get('NDRE', 0) > 0.4 else '⚠ Low'}</td>
                            </tr>
                            <tr>
                                <td style="padding: 8px;">NDWI</td>
                                <td style="padding: 8px;">{indices.get('NDWI', 'N/A'):.4f}</td>
                                <td style="padding: 8px;">{'✓ Good' if indices.get('NDWI', 0) > 0.3 else '⚠ Low'}</td>
                            </tr>
                        </table>
                    </div>
                    
                    <div style="background-color: #fff; padding: 15px; margin: 15px 0;">
                        <h4>Recommended Actions</h4>
                        <ul>
                            <li>Monitor soil moisture levels</li>
                            <li>Check for pest infestations</li>
                            <li>Consider supplementary irrigation</li>
                            <li>Contact local agricultural extension officer</li>
                        </ul>
                    </div>
                    
                    <p style="font-size: 12px; color: #666;">
                        This is an automated alert from the Crop Stress Detection System. 
                        Please verify with on-ground observations.
                    </p>
                </div>
            </body>
        </html>
        """
        
        return subject, body
    
    def send_email_alert(self, recipient_email, farm_name, district, stress_level, indices):
        """
        Send alert via email
        
        Args:
            recipient_email (str): Recipient email address
            farm_name (str): Farm name
            district (str): District name
            stress_level (str): Stress level
            indices (dict): Spectral indices dictionary
            
        Returns:
            bool: Success status
        """
        if not ALERT_EMAIL_ENABLED:
            print("Email alerts are disabled in configuration")
            return False
        
        try:
            subject, body = self.create_email_alert(recipient_email, farm_name, district, stress_level, indices)
            
            # Create message
            msg = MIMEMultipart('alternative')
            msg['Subject'] = subject
            msg['From'] = SENDER_EMAIL
            msg['To'] = recipient_email
            
            msg.attach(MIMEText(body, 'html'))
            
            # Send email
            with smtplib.SMTP(SMTP_SERVER, SMTP_PORT) as server:
                server.starttls()
                server.login(SENDER_EMAIL, SENDER_PASSWORD)
                server.send_message(msg)
            
            print(f"✓ Email alert sent to {recipient_email}")
            self.alert_history.append({
                'timestamp': datetime.now(),
                'type': 'email',
                'recipient': recipient_email,
                'farm': farm_name,
                'status': stress_level
            })
            return True
        
        except Exception as e:
            print(f"✗ Failed to send email alert: {e}")
            return False
    
    def create_sms_alert(self, farm_name, district, stress_level, indices):
        """
        Create SMS alert message (character limited)
        
        Args:
            farm_name (str): Farm name
            district (str): District name
            stress_level (str): Stress level
            indices (dict): Spectral indices
            
        Returns:
            str: SMS message
        """
        emoji = "🔴" if stress_level == "Critical Stress" else "🟡"
        
        message = (
            f"{emoji} CROP STRESS ALERT\n"
            f"Farm: {farm_name}\n"
            f"District: {district}\n"
            f"Status: {stress_level}\n"
            f"NDVI: {indices.get('NDVI', 0):.2f} | "
            f"NDRE: {indices.get('NDRE', 0):.2f}\n"
            f"Check app for details"
        )
        
        return message
    
    def send_sms_alert(self, phone_number, farm_name, district, stress_level, indices):
        """
        Send alert via SMS (requires Twilio or similar service)
        
        Args:
            phone_number (str): Recipient phone number
            farm_name (str): Farm name
            district (str): District name
            stress_level (str): Stress level
            indices (dict): Spectral indices
            
        Returns:
            bool: Success status
        """
        if not ALERT_SMS_ENABLED:
            print("SMS alerts are disabled in configuration")
            return False
        
        try:
            # This is a placeholder for Twilio integration
            # Uncomment and configure if using Twilio
            # from twilio.rest import Client
            # client = Client(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN)
            
            message = self.create_sms_alert(farm_name, district, stress_level, indices)
            
            # message = client.messages.create(
            #     body=message,
            #     from_=TWILIO_PHONE_NUMBER,
            #     to=phone_number
            # )
            
            print(f"✓ SMS alert prepared for {phone_number}")
            print(f"Message: {message}")
            
            self.alert_history.append({
                'timestamp': datetime.now(),
                'type': 'sms',
                'recipient': phone_number,
                'farm': farm_name,
                'status': stress_level
            })
            return True
        
        except Exception as e:
            print(f"✗ Failed to send SMS alert: {e}")
            return False
    
    def send_alert(self, contact_info, farm_name, district, stress_level, indices, alert_type='email'):
        """
        Generic alert sender
        
        Args:
            contact_info (str): Email or phone number
            farm_name (str): Farm name
            district (str): District name
            stress_level (str): Stress level
            indices (dict): Spectral indices
            alert_type (str): 'email' or 'sms'
            
        Returns:
            bool: Success status
        """
        if not self.should_trigger_alert(stress_level):
            return False
        
        if alert_type == 'email':
            return self.send_email_alert(contact_info, farm_name, district, stress_level, indices)
        elif alert_type == 'sms':
            return self.send_sms_alert(contact_info, farm_name, district, stress_level, indices)
        else:
            print(f"Unknown alert type: {alert_type}")
            return False
    
    def get_alert_history(self):
        """Get history of sent alerts"""
        return self.alert_history
    
    def generate_alert_report(self):
        """Generate summary report of alerts sent"""
        if not self.alert_history:
            return "No alerts sent yet"
        
        report = f"Alert Report - Total Alerts: {len(self.alert_history)}\n"
        report += "="*50 + "\n"
        
        for alert in self.alert_history:
            report += f"[{alert['timestamp']}] {alert['type'].upper()}\n"
            report += f"  Farm: {alert['farm']}, Status: {alert['status']}\n"
        
        return report


if __name__ == "__main__":
    # Example usage
    alert_system = AlertSystem()
    
    # Evaluate stress levels
    print("Stress Level Evaluation:")
    print("-" * 40)
    
    test_cases = [
        {'NDVI': 0.75, 'NDRE': 0.55, 'NDWI': 0.35},  # Healthy
        {'NDVI': 0.55, 'NDRE': 0.35, 'NDWI': 0.15},  # Mild Stress
        {'NDVI': 0.35, 'NDRE': 0.25, 'NDWI': -0.05},  # Critical Stress
    ]
    
    for indices in test_cases:
        stress = alert_system.evaluate_stress_level(indices['NDRE'], indices['NDVI'])
        should_alert = alert_system.should_trigger_alert(stress)
        print(f"Indices: {indices}")
        print(f"  → Stress Level: {stress}")
        print(f"  → Alert Trigger: {should_alert}\n")
