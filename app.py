import streamlit as st
from docx import Document
from io import BytesIO
import requests
from bs4 import BeautifulSoup
from openai import OpenAI
import os
import difflib

# -- OpenAI setup --
client = OpenAI(api_key=st.secrets["OPENAI_API_KEY"])

# -- Page Setup --
st.set_page_config(page_title="AI Resume Tailor", layout="wide")
st.title("🎯 AI Resume Tailor")
st.markdown("Upload your resume and paste a job description URL. We’ll tailor your resume with keywords to beat the ATS.")

# -- Upload Resume --
resume_file = st.file_uploader("📄 Upload Your Resume (.docx)", type=["docx"])

# -- Paste Job Description URL --
jd_url = st.text_input("🔗 Paste Job Description URL (e.g. LinkedIn, Amazon Jobs, Greenhouse)")

# -- Helpers --
def extract_text_from_docx(docx_file):
    doc = Document(docx_file)
    return "\n".join([para.text for para in doc.paragraphs])

def fetch_job_description_from_url(url):
    try:
        headers = {'User-Agent': 'Mozilla/5.0'}
        response = requests.get(url, headers=headers, timeout=10)
        soup = BeautifulSoup(response.content, 'html.parser')
        text = soup.get_text(separator="\n", strip=True)
        return text[:5000]
    except Exception as e:
        return f"❌ Error fetching JD: {e}"

def generate_docx_from_text(base_docx_file, new_text):
    original_doc = Document(base_docx_file)
    new_doc = Document()
    styles = original_doc.styles
    for style in styles:
        try:
            new_doc.styles.add_style(style.name, style.type)
        except:
            pass
    for para in new_text.split('\n'):
        if para.strip() == "":
            new_doc.add_paragraph()
        else:
            new_doc.add_paragraph(para.strip())
    buffer = BytesIO()
    new_doc.save(buffer)
    buffer.seek(0)
    return buffer

def highlight_diff(original_text, modified_text):
    original_lines = original_text.splitlines()
    modified_lines = modified_text.splitlines()
    matcher = difflib.SequenceMatcher(None, original_lines, modified_lines)
    original_highlighted = []
    modified_highlighted = []
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == 'equal':
            original_highlighted.extend(original_lines[i1:i2])
            modified_highlighted.extend(modified_lines[j1:j2])
        elif tag in ('replace', 'delete'):
            for line in original_lines[i1:i2]:
                original_highlighted.append(f"**🟥 {line}**")
        if tag in ('replace', 'insert'):
            for line in modified_lines[j1:j2]:
                modified_highlighted.append(f"**🟩 {line}**")
    return "\n\n".join(original_highlighted), "\n\n".join(modified_highlighted)

# -- Main App Logic --
if resume_file and jd_url:
    resume_text = extract_text_from_docx(resume_file)
    jd_text = fetch_job_description_from_url(jd_url)

    st.subheader("🔍 Job Description Preview")
    st.text_area("Job Description (from URL)", jd_text, height=200)

    if st.button("✍️ Tailor My Resume with GPT"):
        with st.spinner("Tailoring your resume with GPT-4o..."):
            prompt = f"""
You are a resume optimization assistant. Your job is to tailor a candidate's resume to match a job description.

Instructions:
- Embed relevant keywords and skills from the JD into the resume.
- Focus on Experience, Summary, and Skills sections.
- Maintain the original tone and metrics.
- Do not fabricate experience. Reword where needed to match the JD.

Resume:
{resume_text}

Job Description:
{jd_text}
"""
            try:
                response = client.chat.completions.create(
                    model="gpt-4o",
                    messages=[
                        {"role": "system", "content": "You are a resume optimization assistant."},
                        {"role": "user", "content": prompt}
                    ],
                    temperature=0.3,
                )

                tailored_resume = response.choices[0].message.content.strip()
                st.session_state["tailored_resume"] = tailored_resume

                original_diff, modified_diff = highlight_diff(resume_text, tailored_resume)

                col1, col2 = st.columns(2)
                with col1:
                    st.subheader("🔍 Original Resume")
                    st.markdown(original_diff, unsafe_allow_html=True)
                with col2:
                    st.subheader("🔄 Tailored Resume")
                    st.markdown(modified_diff, unsafe_allow_html=True)

                st.download_button(
                    label="📥 Download Tailored Resume (.docx)",
                    data=generate_docx_from_text(resume_file, tailored_resume),
                    file_name="Tailored_Resume.docx",
                    mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document"
                )

                st.success("✅ Resume tailored and ready for download.")

            except Exception as e:
                st.error(f"❌ GPT Error: {e}")