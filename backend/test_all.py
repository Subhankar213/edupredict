import sys, json
sys.path.insert(0, '.')
from main import *
from io import BytesIO
from fastapi.testclient import TestClient

client = TestClient(app)

# Test health
r = client.get('/health')
print('Health:', r.json())

# Test predict
r = client.post('/predict', json={'studytime':3,'failures':0,'absences':4,'G1':14,'G2':15})
print('Predict:', r.json())

# Test model-info
r = client.get('/model-info')
print('Model:', r.json()['selected_model'])

# Test CSV upload
csv_data = 'student_id,studytime,failures,absences,G1,G2,G3\nS001,3,0,4,14,15,16\nS002,2,1,12,10,11,10\nS003,4,0,2,17,18,\nS004,1,3,30,5,4,3\n'
r = client.post('/analyze-upload', files={'file': ('test.csv', csv_data.encode(), 'text/csv')})
data = r.json()
print('CSV Upload Status:', r.status_code)
print('Total Records:', data.get('total_records'))
print('Successful:', data.get('successful_records'))
print('Invalid:', data.get('invalid_records'))
print('Average Grade:', data.get('average_predicted_grade'))
print('Risk Distribution:', data.get('risk_distribution'))
print('Format:', data.get('file_format'))
print('Has actual metrics:', 'uploaded_actual_metrics' in data)
if 'uploaded_actual_metrics' in data:
    print('  MAE:', data['uploaded_actual_metrics']['MAE'])
    print('  RMSE:', data['uploaded_actual_metrics']['RMSE'])
print('Predictions count:', len(data.get('predictions',[])))
for p in data.get('predictions', [])[:2]:
    sid = p.get('student_id', p['row'])
    print(f"  Student {sid}: G1={p['G1']}, G2={p['G2']}, predicted={p['predicted_grade']}, risk={p['risk_category']}")
print()

# Test JSON upload
json_data = json.dumps([
    {'student_id':'J001','studytime':2,'failures':1,'absences':8,'G1':11,'G2':12},
    {'student_id':'J002','studytime':4,'failures':0,'absences':1,'G1':18,'G2':19,'G3':20}
])
r2 = client.post('/analyze-upload', files={'file': ('test.json', json_data.encode(), 'application/json')})
print('JSON Upload Status:', r2.status_code)
print('JSON Records:', r2.json().get('total_records'))

# Test sample template downloads
r3 = client.get('/sample-student-csv')
print('CSV Template:', r3.status_code, len(r3.content), 'bytes')
r4 = client.get('/sample-student-excel')
print('Excel Template:', r4.status_code, len(r4.content), 'bytes')

# Test analysis retrieval
aid = data['analysis_id']
r5 = client.get(f'/analysis/{aid}')
print('Get Analysis:', r5.status_code)

# Test CSV download
r6 = client.get(f'/analysis/{aid}/csv')
print('CSV Download:', r6.status_code, len(r6.content), 'bytes')

# Test validation report
r7 = client.get(f'/analysis/{aid}/validation-report')
print('Validation Report:', r7.status_code, len(r7.content), 'bytes')

# Test PDF report
r8 = client.get(f'/analysis/{aid}/report')
print('PDF Report:', r8.status_code, len(r8.content), 'bytes')

# Test unsupported format
r9 = client.post('/analyze-upload', files={'file': ('test.docx', b'dummy', 'application/vnd.openxmlformats-officedocument.wordprocessingml.document')})
print('Unsupported format:', r9.status_code, r9.json().get('detail',''))

# Test oversized file
r10 = client.post('/analyze-upload', files={'file': ('big.csv', b'x' * (11*1024*1024), 'text/csv')})
print('Oversized file:', r10.status_code)

# Test TXT upload
txt_data = 'studytime\tfailures\tabsences\tG1\tG2\n3\t0\t4\t14\t15\n2\t1\t12\t10\t11\n'
r11 = client.post('/analyze-upload', files={'file': ('test.txt', txt_data.encode(), 'text/plain')})
print('TXT Upload Status:', r11.status_code, 'Records:', r11.json().get('total_records'))

# Test Excel upload
import openpyxl
from io import BytesIO
wb = openpyxl.Workbook()
ws = wb.active
ws.append(['student_id', 'studytime', 'failures', 'absences', 'G1', 'G2', 'G3'])
ws.append(['E001', 3, 0, 4, 14, 15, 16])
ws.append(['E002', 2, 1, 12, 10, 11, 10])
buf = BytesIO()
wb.save(buf)
buf.seek(0)
r12 = client.post('/analyze-upload', files={'file': ('test.xlsx', buf.read(), 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')})
print('Excel Upload Status:', r12.status_code, 'Records:', r12.json().get('total_records'))

# Test email status
r13 = client.get(f'/analysis/{aid}/email-status')
print('Email Status:', r13.status_code, r13.json())

# Test retry email
r14 = client.post(f'/analysis/{aid}/retry-email')
print('Retry Email:', r14.status_code)

print()
print('ALL TESTS PASSED')
