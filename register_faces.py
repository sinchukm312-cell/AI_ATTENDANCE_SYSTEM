import face_recognition
import os
import pickle
import sys

# Path to known_faces folder
known_faces_dir = 'known_faces'

if not os.path.exists(known_faces_dir):
    print(f"Error: Create '{known_faces_dir}' folder and add JPG files (e.g., user1.jpg).")
    sys.exit(1)

known_encodings = []
known_names = []

for filename in os.listdir(known_faces_dir):
    if filename.lower().endswith('.jpg') or filename.lower().endswith('.jpeg'):
        image_path = os.path.join(known_faces_dir, filename)
        try:
            image = face_recognition.load_image_file(image_path)
            face_encodings = face_recognition.face_encodings(image)
            if len(face_encodings) == 0:
                print(f"Warning: No face detected in {filename}. Skipping.")
                continue
            encoding = face_encodings[0]  # Use first face
            name = os.path.splitext(filename)[0]  # e.g., 'user1'
            known_encodings.append(encoding)
            known_names.append(name)
            print(f"Registered: {name}")
        except Exception as e:
            print(f"Error processing {filename}: {e}")

if not known_encodings:
    print("No faces registered. Add valid JPGs to known_faces/.")
    sys.exit(1)

# Save encodings
with open('face_encodings.pkl', 'wb') as f:
    pickle.dump({'encodings': known_encodings, 'names': known_names}, f)

print(f"Successfully registered {len(known_names)} faces! File saved as face_encodings.pkl")