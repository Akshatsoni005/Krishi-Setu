import os
from datetime import datetime
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image, Table, TableStyle, PageBreak
from reportlab.lib.units import inch

class AgriGuardReportGenerator:
    """
    Industry-grade PDF report generator for crop insurance and government verification.
    Generates professional 'Certificates of Analysis'.
    """
    
    def __init__(self, output_dir='outputs/reports'):
        self.output_dir = output_dir
        os.makedirs(self.output_dir, exist_ok=True)
        self.styles = getSampleStyleSheet()
        self._create_custom_styles()

    def _create_custom_styles(self):
        self.styles.add(ParagraphStyle(
            name='MainTitle',
            parent=self.styles['Title'],
            fontSize=24,
            textColor=colors.HexColor("#1B5E20"),
            spaceAfter=20
        ))
        self.styles.add(ParagraphStyle(
            name='SubHeader',
            parent=self.styles['Heading2'],
            fontSize=14,
            textColor=colors.HexColor("#2E7D32"),
            spaceBefore=12,
            spaceAfter=6
        ))
        self.styles.add(ParagraphStyle(
            name='StatusLabel',
            parent=self.styles['Normal'],
            fontSize=12,
            fontWeight='bold',
            textColor=colors.whitesmoke,
            backColor=colors.HexColor("#2E7D32"),
            borderPadding=5,
            alignment=1
        ))

    def generate_certificate(self, data, map_image_path, filename="health_certificate.pdf"):
        """
        Generates a professional PDF certificate.
        """
        output_path = os.path.join(self.output_dir, filename)
        doc = SimpleDocTemplate(output_path, pagesize=letter)
        story = []

        # 1. Header & Logo (Text-based branding for now)
        story.append(Paragraph("AgriGuard AI - Crop Health Certificate", self.styles['MainTitle']))
        story.append(Paragraph(f"Verification ID: AGRI-{datetime.now().strftime('%Y%m%d')}-{data.get('farm_id', '001')}", self.styles['Normal']))
        story.append(Paragraph(f"Date of Analysis: {datetime.now().strftime('%B %d, %Y')}", self.styles['Normal']))
        story.append(Spacer(1, 0.2 * inch))

        # 2. Farm Information Table
        info_data = [
            [Paragraph("<b>Farm Information</b>", self.styles['SubHeader']), ""],
            ["Farm Identifier:", data.get('name', 'Custom Plot')],
            ["Location:", data.get('location', 'Raipur, Chhattisgarh')],
            ["Coordinates:", f"{data.get('lat', 'N/A')}, {data.get('lon', 'N/A')}"],
            ["Analysis Period:", f"{data.get('start_date', 'N/A')} to {data.get('end_date', 'N/A')}"]
        ]
        t = Table(info_data, colWidths=[2 * inch, 4 * inch])
        t.setStyle(TableStyle([
            ('SPAN', (0, 0), (1, 0)),
            ('BOTTOMPADDING', (0, 0), (1, 0), 12),
            ('GRID', (0, 1), (-1, -1), 0.5, colors.grey),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ]))
        story.append(t)
        story.append(Spacer(1, 0.3 * inch))

        # 3. High-Resolution Visualization
        story.append(Paragraph("High-Resolution Stress Visualization (1m AI precision)", self.styles['SubHeader']))
        if os.path.exists(map_image_path):
            img = Image(map_image_path, width=5 * inch, height=5 * inch)
            story.append(img)
            story.append(Paragraph("<i>Figure 1: Computationally upscaled NDVI heatmap showing localized vegetation stress.</i>", self.styles['Italic']))
        else:
            story.append(Paragraph("[Image missing or failed to render]", self.styles['Normal']))
        
        story.append(PageBreak())

        # 4. Intelligence Metrics
        story.append(Paragraph("Detailed Analytical Metrics", self.styles['SubHeader']))
        
        # Determine status color
        status_color = colors.HexColor("#2E7D32") # Green
        if "Stress" in data.get('status', ''): status_color = colors.HexColor("#F9A825") # Orange
        if "Critical" in data.get('status', ''): status_color = colors.HexColor("#C62828") # Red

        metrics_data = [
            ["Metric", "Value", "Status / Interpretation"],
            ["Mean NDVI", f"{data.get('ndvi', 0):.3f}", "Healthy" if data.get('ndvi', 0) > 0.6 else "Stressed"],
            ["Z-Score (Temporal Anomaly)", f"{data.get('z_score', 0):.2f}", "Significant Anomaly" if data.get('z_score', 0) < -1.5 else "Stable"],
            ["NDWI (Moisture Index)", f"{data.get('ndwi', 0):.3f}", "Water Stressed" if data.get('ndwi', 0) < 0.2 else "Adequate"],
            ["Stressed Area %", f"{data.get('stress_area_pct', 0)}%", data.get('status', 'Normal')]
        ]
        
        tm = Table(metrics_data, colWidths=[2 * inch, 1.5 * inch, 2.5 * inch])
        tm.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#2E7D32")),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
            ('TOPPADDING', (0, 0), (-1, -1), 8),
        ]))
        story.append(tm)
        story.append(Spacer(1, 0.4 * inch))

        # 4.3 Multi-Sensor Disease Risk Assessment
        if data.get('disease_risk_score', 0) > 0 or data.get('disease_risk_zone', 'N/A') != 'N/A':
            story.append(Paragraph("Multi-Factor Disease Risk Assessment", self.styles['SubHeader']))
            story.append(Paragraph("Predictive risk scoring from 6 satellite + weather sources (Sentinel-2, Sentinel-1 SAR, Landsat 8/9, MODIS, ERA5, CHIRPS).", self.styles['Normal']))
            story.append(Spacer(1, 0.1 * inch))

            risk_zone = data.get('disease_risk_zone', 'N/A').upper()
            zone_color = colors.HexColor("#2E7D32")
            if risk_zone in ('HIGH', 'CRITICAL'):
                zone_color = colors.HexColor("#C62828")
            elif risk_zone == 'MODERATE':
                zone_color = colors.HexColor("#F9A825")

            risk_data = [
                ["Risk Metric", "Value"],
                ["Composite Risk Score", f"{data.get('disease_risk_score', 0)}/100"],
                ["Risk Zone", risk_zone],
                ["Dominant Threat", data.get('disease_dominant_type', 'N/A')],
            ]
            # Add individual risk breakdown if available
            breakdown = data.get('risk_breakdown', {})
            if breakdown:
                for rtype, score in breakdown.items():
                    risk_data.append([rtype.replace('_', ' ').title(), f"{score}"])

            tr = Table(risk_data, colWidths=[3 * inch, 3 * inch])
            tr.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), zone_color),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
                ('TOPPADDING', (0, 0), (-1, -1), 6),
            ]))
            story.append(tr)
            story.append(Spacer(1, 0.3 * inch))

        # 4.4 Environmental Intelligence
        env = data.get('environmental_data', {})
        if env:
            story.append(Paragraph("Environmental Intelligence (Satellite Weather)", self.styles['SubHeader']))
            env_data = [
                ["Parameter", "Value", "Source"],
                ["Air Temperature", f"{env.get('temperature', 'N/A')}°C", "ERA5-Land"],
                ["Max Temperature", f"{env.get('temp_max', 'N/A')}°C", "ERA5-Land"],
                ["Relative Humidity", f"{env.get('humidity', 'N/A')}%", "ERA5-Land"],
                ["Rainfall (7-day)", f"{env.get('rainfall_7d', 'N/A')} mm", "CHIRPS"],
                ["Rainfall (14-day)", f"{env.get('rainfall_14d', 'N/A')} mm", "CHIRPS"],
            ]
            sm = env.get('soil_moisture_sar')
            if sm is not None:
                env_data.append(["Soil Moisture (SAR)", f"{sm} dB", "Sentinel-1"])

            te = Table(env_data, colWidths=[2 * inch, 2 * inch, 2 * inch])
            te.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#1565C0")),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
                ('TOPPADDING', (0, 0), (-1, -1), 6),
            ]))
            story.append(te)
            story.append(Spacer(1, 0.3 * inch))

        # 4.5 Disease & Pattern Analysis
        if data.get('disease_count', 0) > 0:
            story.append(Paragraph("Early Disease & Pest Pattern Analysis", self.styles['SubHeader']))
            story.append(Paragraph(f"<b>ALERT:</b> Our spatial AI detected <b>{data.get('disease_count')} localized anomalies</b> consistent with potential fungal or pest outbreaks. These spots show high moisture but low vegetation health, which is a key indicator of non-abiotic stress.", self.styles['Normal']))
            story.append(Spacer(1, 0.2 * inch))

        # 5. Professional Recommendation
        story.append(Paragraph("Official Recommendation", self.styles['SubHeader']))
        story.append(Paragraph(data.get('recommendation', "No immediate action required. Regular monitoring recommended."), self.styles['Normal']))
        
        story.append(Spacer(1, 0.5 * inch))
        
        # 6. Disclaimer & Signature
        story.append(Paragraph("<b>Legal Disclaimer:</b> This report is generated using satellite remote sensing and machine learning algorithms. While highly accurate for trend analysis, on-ground verification is recommended for legal proceedings. AgriGuard AI is not liable for outcomes based on automated decisions.", self.styles['Normal']))
        
        story.append(Spacer(1, 0.5 * inch))
        story.append(Paragraph("__________________________", self.styles['Normal']))
        story.append(Paragraph("Authorized AI Verification System", self.styles['Normal']))

        doc.build(story)
        print(f"✓ Professional Certificate generated: {output_path}")
        return output_path
