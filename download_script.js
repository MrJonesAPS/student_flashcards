(async function downloadStudentPhotos() {
    // Helper function to delay execution
    function delay(ms) {
        return new Promise(resolve => setTimeout(resolve, ms));
    }

    // Get the base URL to construct absolute image URLs
    const baseURL = window.location.origin;

    // Select all student elements
    const studentElements = document.querySelectorAll('div.Student');

    if (studentElements.length === 0) {
        alert('No student elements found on this page.');
        return;
    }

    console.log(`Found ${studentElements.length} students. Starting download...`);

    for (let i = 0; i < studentElements.length; i++) {
        const student = studentElements[i];

        // Extract student name
        const nameElement = student.querySelector('.formattedName');
        let studentName = 'Unknown';
        if (nameElement) {
            // The comma marks where the last name ends, not a fixed span index -
            // last names/first names can each span multiple words/spans.
            const parts = Array.from(nameElement.querySelectorAll('span')).map(s => s.textContent.trim());
            const commaIndex = parts.findIndex(p => p.includes(','));

            let lastName, firstName;
            if (commaIndex === -1) {
                // No comma found; fall back to the old assumption.
                lastName = parts[0] || '';
                firstName = parts[1] || '';
            } else {
                lastName = parts.slice(0, commaIndex + 1).join(' ');
                firstName = parts.slice(commaIndex + 1).join(' ');
            }

            // Swap first and last name and remove commas
            studentName = `${firstName}_${lastName}`.replace(/,/g, ''); // Remove commas
        }

        // Extract student ID and trim whitespace
        const idElement = student.querySelector('.StudentID');
        let studentID = '';
        if (idElement) {
            studentID = idElement.textContent.trim();
        }

        // Extract photo URL
        const photoElement = student.querySelector('.Picture img');
        let photoURL = '';
        if (photoElement && photoElement.src) {
            // Convert relative URL to absolute URL if necessary
            photoURL = new URL(photoElement.src, baseURL).href;
        } else {
            console.warn(`No photo found for student: ${studentName}`);
            continue; // Skip if no photo
        }

        // Construct the filename (swapping first and last name, removing commas and collapsing repeated whitespace)
        const filename = `${studentName}_${studentID}.jpg`.replace(/\s+/g, ' ').trim(); // Collapse extra spaces, keep single spaces within names

        try {
            // Fetch the image as a blob
            const response = await fetch(photoURL, { mode: 'cors' });
            if (!response.ok) throw new Error(`Failed to fetch image: ${response.statusText}`);
            const blob = await response.blob();

            // Create a temporary link element
            const link = document.createElement('a');
            const objectURL = URL.createObjectURL(blob);
            link.href = objectURL;
            link.download = filename;

            // Append to the document to make it clickable
            document.body.appendChild(link);
            link.click();

            // Clean up
            URL.revokeObjectURL(objectURL);
            document.body.removeChild(link);

            console.log(`Downloaded: ${filename}`);

            // Delay to prevent browser from blocking downloads
            await delay(1000); // 1 second delay between downloads
        } catch (error) {
            console.error(`Error downloading ${filename}:`, error);
        }
    }

    alert('Download process completed.');
})();

