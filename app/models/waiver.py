from app import db
from datetime import datetime
from app.utils.clock import utc_now


class Waiver(db.Model):
    """Liability waiver model for legal protection"""

    __tablename__ = 'waivers'

    id = db.Column(db.Integer, primary_key=True)

    # Link to booking (optional - waiver can exist without booking for walk-ins)
    booking_id = db.Column(db.Integer, db.ForeignKey('bookings.id'), nullable=True, index=True)

    # Client information
    client_name = db.Column(db.String(200), nullable=False)  # Name from booking
    client_email = db.Column(db.String(200), nullable=False)  # Email for records

    # Digital signature
    legal_name_signature = db.Column(db.String(200), nullable=False)  # Typed full legal name

    # Verification data (for legal proof)
    ip_address = db.Column(db.String(50), nullable=False)
    user_agent = db.Column(db.String(500), nullable=True)

    # Waiver versioning (important if terms change)
    waiver_version = db.Column(db.String(10), nullable=False, default='1.0')

    # Permission to post (GAPS.md G-08): the walk-in waiver's separate box, yes or no, and when.
    may_post = db.Column(db.Boolean, nullable=True)
    may_post_at = db.Column(db.DateTime, nullable=True)

    # Timestamps
    signed_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)

    # Relationship
    booking = db.relationship('Booking', backref=db.backref('waiver', uselist=False))

    def __repr__(self):
        return f'<Waiver {self.id} - {self.client_name} - {self.signed_at}>'

    def to_dict(self):
        """Convert waiver to dictionary for JSON responses"""
        return {
            'id': self.id,
            'booking_id': self.booking_id,
            'client_name': self.client_name,
            'client_email': self.client_email,
            'legal_name_signature': self.legal_name_signature,
            'ip_address': self.ip_address,
            'waiver_version': self.waiver_version,
            'signed_at': self.signed_at.isoformat() if self.signed_at else None,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }

    @staticmethod
    def get_by_booking(booking_id):
        """Get waiver for a specific booking"""
        return Waiver.query.filter_by(booking_id=booking_id).first()

    @staticmethod
    def is_signed(booking_id):
        """Check if waiver is signed for a booking"""
        return Waiver.query.filter_by(booking_id=booking_id).first() is not None


# Current waiver version - increment when terms change
CURRENT_WAIVER_VERSION = '1.2'

# Waiver text. 1.2 (9 Dec 2026) covers riding with the crew and crew meetups as well as
# filming. Not checked by a lawyer: the owners chose to go without one.
WAIVER_TEXT = """
ASSUMPTION OF RISK, WAIVER OF LIABILITY, AND INDEMNITY AGREEMENT

PLEASE READ CAREFULLY BEFORE SIGNING

1. DESCRIPTION OF ACTIVITIES
I am voluntarily taking part in one or more of these activities with Momentum Crew ("Company"): being filmed while snowboarding or skiing, riding on the mountain in the company of the crew and other guests, and crew meetups in town ("Activities"). Momentum Crew is a film crew and a social group of riders. It does not guide, teach or supervise my riding, and I choose where and how I ride. Momentum Crew is not a ski school, a mountain guide or a tour operator.

2. MY OWN RESPONSIBILITY
When I ride in the company of the crew I ride as an independent rider. I decide my own route, speed and stopping places, and I can leave the group at any time. In particular:

• I can already ride well enough for the slopes I choose, and I will say so if a slope is beyond me
• I buy and carry my own lift pass
• I follow the resort's rules, its signs and closures, and the FIS rules of conduct for skiers and snowboarders
• I use my own equipment, I have checked it, and I am advised to wear a helmet
• I hold my own insurance that covers winter sports, mountain rescue and medical care
• Leaving the marked, open pistes is my own decision and at my own risk. Momentum Crew does not assess avalanche or terrain danger for me and does not supply safety equipment
• I will not ride under the influence of alcohol or drugs
• I am 18 or older, or my parent or legal guardian has signed this agreement for me and stays responsible for me

3. ASSUMPTION OF RISK
I acknowledge and understand that participating in snow sports and being filmed while doing so involves INHERENT RISKS that cannot be eliminated regardless of the care taken to avoid injuries. These risks include, but are not limited to:

• Falls, collisions with other participants, obstacles, trees, or terrain features
• Changing weather conditions including snow, ice, fog, and extreme cold
• Variable terrain conditions including moguls, jumps, half-pipes, and unmarked hazards
• Equipment failure or malfunction
• Distraction caused by the filming process or by riding in a group
• Physical exertion and fatigue
• Getting lost or separated from the crew
• Injuries ranging from minor bruises to catastrophic injury or death

I VOLUNTARILY ASSUME ALL RISKS associated with participation in these Activities, whether or not described above.

4. RELEASE AND WAIVER OF LIABILITY
In consideration for being allowed to participate in the Activities, I hereby RELEASE, WAIVE, DISCHARGE, AND COVENANT NOT TO SUE Momentum Crew, its owners, directors, officers, employees, agents, contractors, and representatives (collectively "Releasees") from any and all liability, claims, demands, actions, or causes of action arising out of or related to any loss, damage, or injury, including death, that may be sustained by me, or to any property belonging to me, while participating in the Activities, to the fullest extent the law allows. Nothing in this Agreement limits or excludes any liability that cannot be limited or excluded by law, including liability for intent or gross negligence.

5. INDEMNIFICATION
I agree to INDEMNIFY AND HOLD HARMLESS the Releasees from any loss, liability, damage, or costs, including court costs and attorney fees, that arise from my own actions or negligence while participating in the Activities, including harm I cause to another person.

6. MEDICAL ACKNOWLEDGMENT
I certify that I am physically fit and have no medical conditions that would prevent my full participation in snow sports activities. I understand that the Company does not provide medical or accident insurance and that I am responsible for my own cover.

7. FILM AND PHOTOS
Momentum Crew films me in order to make my film. Momentum Crew will not post or publish footage that shows me unless I have ticked the separate permission box. I can withdraw that permission at any time by writing to Momentum Crew, and footage already posted will then be taken down.

8. GOVERNING LAW
This Agreement is governed by the laws of the Republic of Bulgaria. If any part of it is found to be invalid, the rest stays in force.

9. ACKNOWLEDGMENT OF UNDERSTANDING
I HAVE READ THIS ASSUMPTION OF RISK, WAIVER OF LIABILITY, AND INDEMNITY AGREEMENT, FULLY UNDERSTAND ITS TERMS, UNDERSTAND THAT I HAVE GIVEN UP SUBSTANTIAL RIGHTS BY SIGNING IT, AND SIGN IT FREELY AND VOLUNTARILY WITHOUT ANY INDUCEMENT.

BY TYPING MY FULL LEGAL NAME BELOW, I ACKNOWLEDGE THAT I HAVE READ, UNDERSTOOD, AND AGREE TO BE BOUND BY ALL OF THE TERMS AND CONDITIONS OF THIS AGREEMENT.
"""

