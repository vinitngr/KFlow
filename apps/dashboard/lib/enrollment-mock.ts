/**
 * Sample enrollment rows for the Enrollments view.
 *
 * The enrollment/orders pipeline has no backend yet, so these rows stand in
 * for it — same shape the real feed will produce. Live rows from the course
 * API are merged in front of these, so this file stays the only place that
 * invents people. Delete it once orders exist.
 */

export interface EnrollmentSample {
  id: string;
  name: string;
  phone: string;
  email: string;
  courseId: string;
  courseTitle: string;
  price: number;
  batchName: string;
  enrolledAt: string; // YYYY-MM-DD
  progress: number;
  status: "active" | "stalled" | "completed" | "dropped";
  source: "order" | "demo" | "manual";
  payment: "paid" | "awaiting";
}

export const MOCK_ENROLLMENTS: EnrollmentSample[] = [
  { id: "E-101", name: "Aarav Mehta", phone: "+91 98200 11223", email: "aarav.m@gmail.com", courseId: "CRS-01", courseTitle: "Python for Data", price: 4999, batchName: "Evening Cohort", enrolledAt: "2026-12-11", progress: 42, status: "active", source: "order", payment: "paid" },
  { id: "E-102", name: "Priya Nair", phone: "+91 99400 55221", email: "priya.n@outlook.com", courseId: "CRS-01", courseTitle: "Python for Data", price: 4999, batchName: "Evening Cohort", enrolledAt: "2026-12-10", progress: 18, status: "stalled", source: "order", payment: "paid" },
  { id: "E-103", name: "Rohan Kulkarni", phone: "+91 97690 33410", email: "rohan.k@gmail.com", courseId: "CRS-02", courseTitle: "Spoken English", price: 2999, batchName: "Weekend Batch", enrolledAt: "2026-12-12", progress: 7, status: "active", source: "demo", payment: "awaiting" },
  { id: "E-104", name: "Sneha Patil", phone: "+91 93720 88452", email: "sneha.patil@gmail.com", courseId: "CRS-02", courseTitle: "Spoken English", price: 2999, batchName: "Weekend Batch", enrolledAt: "2026-12-08", progress: 55, status: "active", source: "order", payment: "paid" },
  { id: "E-105", name: "Imran Sheikh", phone: "+91 96540 21907", email: "imran.s@yahoo.com", courseId: "CRS-03", courseTitle: "Digital Marketing Essentials", price: 3499, batchName: "Morning Cohort", enrolledAt: "2026-12-14", progress: 0, status: "active", source: "order", payment: "awaiting" },
  { id: "E-106", name: "Kavya Reddy", phone: "+91 91230 77654", email: "kavya.r@gmail.com", courseId: "CRS-03", courseTitle: "Digital Marketing Essentials", price: 3499, batchName: "Morning Cohort", enrolledAt: "2026-11-28", progress: 91, status: "active", source: "order", payment: "paid" },
  { id: "E-107", name: "Deepak Joshi", phone: "+91 99870 44156", email: "deepak.j@gmail.com", courseId: "CRS-01", courseTitle: "Python for Data", price: 4999, batchName: "Unassigned", enrolledAt: "2026-12-13", progress: 12, status: "active", source: "manual", payment: "awaiting" },
  { id: "E-108", name: "Meera Iyer", phone: "+91 98450 60923", email: "meera.i@gmail.com", courseId: "CRS-02", courseTitle: "Spoken English", price: 2999, batchName: "Weekend Batch", enrolledAt: "2026-11-20", progress: 100, status: "completed", source: "order", payment: "paid" },
  { id: "E-109", name: "Aditya Verma", phone: "+91 97110 50418", email: "aditya.v@gmail.com", courseId: "CRS-04", courseTitle: "Go for Backend", price: 5499, batchName: "Night Cohort", enrolledAt: "2026-11-15", progress: 34, status: "dropped", source: "order", payment: "paid" },
  { id: "E-110", name: "Fatima Khan", phone: "+91 90280 19377", email: "fatima.k@gmail.com", courseId: "CRS-04", courseTitle: "Go for Backend", price: 5499, batchName: "Night Cohort", enrolledAt: "2026-12-04", progress: 23, status: "active", source: "demo", payment: "awaiting" },
];

export interface DemoPendingSample {
  id: string;
  name: string;
  phone: string;
  email: string;
  courseTitle: string;
  requestedAt: string; // YYYY-MM-DD
  preferredBatchName: string | null;
}

export const MOCK_DEMO_PENDING: DemoPendingSample[] = [
  { id: "DJ-201", name: "Nikhil Shetty", phone: "+91 98330 76120", email: "nikhil.s@gmail.com", courseTitle: "Python for Data", requestedAt: "2026-12-14", preferredBatchName: "Evening Cohort" },
  { id: "DJ-202", name: "Ananya Ghosh", phone: "+91 90510 28843", email: "ananya.g@gmail.com", courseTitle: "Spoken English", requestedAt: "2026-12-13", preferredBatchName: null },
  { id: "DJ-203", name: "Harsh Bhatt", phone: "+91 91760 40592", email: "harsh.b@gmail.com", courseTitle: "Go for Backend", requestedAt: "2026-12-12", preferredBatchName: "Night Cohort" },
];
