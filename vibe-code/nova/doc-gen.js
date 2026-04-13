const axios = require('axios');
const fs = require('fs');

const ANTHROPIC_KEY = process.env.ANTHROPIC_API_KEY;

const DOC_TEMPLATES = {
  dentist_intake: `PATIENT INTAKE FORM

Name: {name}
Date of Birth: {dob}
Phone: {phone}
Email: {email}
Insurance Provider: {insurance}
Last Dental Visit: {last_visit}
Reason for Visit: {reason}
Medical Conditions: {conditions}
Current Medications: {medications}
Emergency Contact: {emergency_contact}

Signature: ___________________
Date: {date}`,

  real_estate_buyer: `BUYER REPRESENTATION AGREEMENT

Client Name: {name}
Phone: {phone}
Email: {email}
Budget Range: {budget}
Preferred Areas: {areas}
Property Type: {property_type}
Timeline: {timeline}
Pre-approved: {pre_approved}
Agent: {agent_name}

Date: {date}`,

  estate_planning_intake: `ESTATE PLANNING CONSULTATION INTAKE

Full Legal Name: {name}
Date of Birth: {dob}
Phone: {phone}
Email: {email}
Marital Status: {marital_status}
Dependents: {dependents}
Estimated Assets: {assets}
Existing Will/Trust: {existing_docs}
Primary Goals: {goals}
Referred By: {referral}

Date: {date}`,
};

async function generateDocument(docType, clientData) {
  let template = DOC_TEMPLATES[docType];

  if (!template) {
    const response = await axios.post(
      'https://api.anthropic.com/v1/messages',
      {
        model: 'claude-sonnet-4-5',
        max_tokens: 1000,
        messages: [{
          role: 'user',
          content: `Generate a professional ${docType} document for this client: ${JSON.stringify(clientData)}. Format it cleanly with proper sections. Return plain text only.`
        }]
      },
      {
        headers: {
          'x-api-key': ANTHROPIC_KEY,
          'anthropic-version': '2023-06-01',
          'content-type': 'application/json'
        }
      }
    );

    template = response.data.content[0].text;
  }

  // Fill template with client data
  let filled = template;
  for (const [key, value] of Object.entries(clientData)) {
    filled = filled.replace(new RegExp(`{${key}}`, 'g'), value || '___');
  }

  // Fill remaining placeholders
  filled = filled.replace(/{date}/g, new Date().toLocaleDateString());
  filled = filled.replace(/\{[^}]+\}/g, '___');

  const fileName = `/tmp/nova-doc-${docType}-${Date.now()}.txt`;
  fs.writeFileSync(fileName, filled);

  console.log(`[NOVA] Document generated: ${fileName}`);

  return { fileName, content: filled };
}

async function generateAndEmailDoc(docType, clientData, recipientEmail) {
  const doc = await generateDocument(docType, clientData);

  const emailResponse = await axios.post(
    'https://api.resend.com/emails',
    {
      from: 'NOVA Docs <docs@phantomcapital.io>',
      to: recipientEmail,
      subject: `Your ${docType.replace(/_/g, ' ')} document`,
      html: `<p>Hi ${clientData.name},</p><p>Please find your document below:</p><pre>${doc.content}</pre>`,
    },
    {
      headers: {
        Authorization: `Bearer ${process.env.RESEND_KEY}`
      }
    }
  );

  return { doc, email: emailResponse.data };
}

module.exports = {
  generateDocument,
  generateAndEmailDoc
};
