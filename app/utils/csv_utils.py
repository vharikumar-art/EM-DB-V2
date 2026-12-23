import io
import re
from typing import Any

import pandas as pd

from app.utils.domain_mapper import map_domain
from app.utils.email_validator import is_valid_email, normalize_email

ALLOWED_DOMAIN_GROUPS: list[str] = [
    "0/5", "3D", "3D Computer Graphics", "3D Modeling", "3D/4D-Printing", "5 0", "5 0 Underwater Aquatic Communication",
    "5G", "5G 6G", "5G/6G", "6G", "a specific emphasis on 5G", "Absorber", "Ac", "Academic", "Academic Performance Analytics",
    "Acceptance", "Access", "Accountability", "Accounting", "Accuracy", "Acquisition", "Acquisitions", "Active", "Activity",
    "Actuators", "Ad Hoc", "Ad-hoc", "Adaptability", "Adaptable", "Adaptation", "Adaptive", "Adaptive Control", "Additional Affiliations",
    "Additive Manufacturing", "Adequacy", "Administration", "Adoption", "Adult", "Advanced", "Advanced Control Theory",
    "Advanced Machine Learning", "Adversarial Machine Learning", "Advertising", "Advocacy", "Aerodynamic", "Aerodynamics",
    "Aerospace", "Aerospace Engineering", "Affairs", "Affective", "Agent", "Agent-based", "Agents", "Agile Methods", "Aging",
    "Agricultural", "Agriculture", "Agriculture Plant Nutrition", "Agriculture/Environmental", "Agro-environmental", "Agroecology",
    "AI and Big Data Analytics", "AI Artificial intelligence", "AI BCI Cognitive EEG Nano", "AI Blockchain CyberSecurity Edge Computing",
    "AI Governance", "AI Healthcare", "AI Machine Learning", "AI techniques", "AI-Assisted", "AI-Driven", "AI-Enabled", "AI/ML",
    "AI/ML for Next-G Networks", "Aided", "Air", "Aircraft", "Airport", "Algorithm", "Algorithmic", "Algorithmic trading", "Algorithms",
    "Alleviation", "Allied", "Allocation", "Alzheimer", "Ambient Intelligence", "Analog", "Analysis AI", "Analysis/Processing", "Analytic",
    "Analytical", "Analytics", "Analytics Artificial Intelligence", "Analytics Computer", "Analytics Computer Animation", "Analytics Data Mining",
    "Analytics Intelligent", "Analytics Internet of Things", "and/or", "Animation", "ANN", "Anomalies", "Anomaly Detection", "Antenna",
    "Antenna Design IoT Internet", "Antenna Engineering", "Antennas", "Antennas and Propagation", "Antimicrobial", "Anxiety", "Application",
    "Applications and Implementations", "Applications of IoTs", "ApplicationsThermal", "Applied", "Applied AI to Medicine Energy",
    "Applied Artificial Intelligence", "Applied Chemistry", "Applied Economics", "Applied Machine Learning", "Applied Mathematics",
    "Applied mechanics", "Approach", "Approaches", "Aquatic", "AR", "AR/VR", "Architecture", "Architectures", "Area", "Aritifical", "Arm",
    "Arrhythmia", "Artifact", "Artifical", "Artificial", "Artificial Intelligence", "Artificial Intelligence/Machine Learning", "Artificial neural",
    "Artificial Neural Networks", "ArtificialIntelligence", "Arts", "Aspect", "Assessment", "assessment and management", "Assets", "Assisted",
    "Assistive", "Associations", "Assurance", "Atmospheric", "Atrial", "Attack", "Attacks", "Audio", "Audio and Video processing",
    "Audio and Video processing multimedia", "Audit", "Auditing", "Augmented Reality", "augmented reality/virtual reality", "Auscultation",
    "Automated", "Automatic Control", "Automation", "Automation and robotics", "Automation Control", "Automation Engineering Computer Science",
    "Automation Engineering Computer Science Engineering", "Automation Robotics", "Automations", "Autonomous", "Autonomous Agents",
    "Autonomous Mobile Robots", "Autonomous Systems", "Autonomous Vehicles", "Aviation", "Avionics", "Awareness", "B2B", "B5G", "Band",
    "Bank", "Banking", "Banking and Finance", "Based", "Basic", "BASICS", "Basin", "Batteries", "Bayesian Belief Network Fuzzy",
    "Bayesian inference", "Bayesian Statistics", "BCI Preventive Healthcare Mental Health", "Behavior", "Behavioral", "Behavioral Finance",
    "Behavioral/Experimental", "Behaviors", "Behaviour", "BEM", "BI", "Bias", "Biases", "Big Data", "Big Data Analytics", "BigData", "Binaural",
    "Bio", "Bio-inspired", "Bio-mechanics", "Bio-medical Image Processing", "Bio-medical Signal Image Processing", "Bio-medical Signal/Image Processing",
    "Bio-Sensor", "Bioapplications", "Biochemistry Molecular Dynamics Deep Learning", "Biodiversity", "Bioelectronics", "Bioengineering",
    "Bioethics", "Biogeochemical", "Bioinformatics", "Bioinformatics and Computational Biology", "Bioinformatics Artificial Intelligence Machine Learning",
    "Bioinformatics Biomedical", "Bioinformatics Biomedical Engineering", "Bioinformatics Data Analytics Soft Computing", "Biological", "Biology",
    "Biomarkers", "Biomaterials", "Biomedical", "Biomedical Computer Vision Big Data", "Biomedical Computing", "Biomedical Engineering",
    "Biomedical Informatics", "Biomedical Signal Processing", "Biomedicine", "Biometrics", "Biometrics Security Machine Vision",
    "Biometrics Security Machine Vision Electrical", "Biopharmaceutical", "Biopharmaceutics", "Biostatistics", "Biotechnology", "Bisnis Education",
    "Blended", "blended learning", "Block-chain", "Block-chain and data mining", "Blockchain", "Blockchain Security", "blockchain-based exchanges",
    "Board", "Boards", "Body", "Body Imaging", "Boundary", "Brain", "Brain Computer Interface", "Brand", "Branding", "Breast", "Broadband",
    "broadband technologies", "Building", "Built Environment", "Business", "Business Analysis", "Business Analytics", "Business and Management Digital Leadership",
    "Business Anthropology", "Business economics", "business ethics", "Business Intelligence", "Business Management", "Business Model Innovation",
    "business strategy", "Business to Business Consumer Social", "business-government", "Business-to-business", "Buyer", "CADCAM", "Calibration",
    "Camera", "Cancer", "Cancer Detection Bioinformatics", "Cancer genomics", "Cancer genomics Machine Learning", "Cancer genomics Machine Learning Computational",
    "Capital", "Capture", "Carbon", "Cardiac", "Cardiology", "Cardiovascular", "Care", "CCTV", "Cellulose", "Centers", "CFD", "Chains", "Challenges",
    "Change", "Change Management", "Changes", "Channel", "Chaotic", "Chaotic Signals", "Chaotic Signals Computational Science Dynamical", "Characteristic Mode Analysis",
    "Characteristics", "Characterization", "Chemical", "Chemistry", "Chitin", "Choice", "Circuit", "Circuit design", "Circuits", "Circular Economy",
    "Circularly", "Cities", "Cities and Climate Change", "Civic", "Civil", "Clean", "Client-server", "Climate", "Climate Change", "Climate-resilient",
    "climate-smart", "Clinical", "Clinical Datasets", "clinical decision", "clinical decision support systems", "Clinical Science", "Cloud", "Cloud Computing",
    "Cloud Security", "cloud-native", "Cloud/Fog", "Cloud/Fog/Edge servers", "CO2", "Coaching", "Coding", "Cognition", "Cognitive", "Cognitive EEG",
    "cognitive robotics", "CogWiSANs", "Collaboration", "Collaborative", "Collaborative Learning", "Collective", "Colleges", "Com", "Comfort", "Commerce",
    "Communication", "Communication Engineering", "Communication Engineering Machine Learning Microwave", "communication networks", "Communication Systems",
    "Communications", "Communications and Networks", "Communities", "Community", "Compensation", "Competition", "Complaints", "Completions", "Complex",
    "complex systems", "Complexity", "Compliance", "Composite", "Composite Materials", "Compressed", "Compression", "Computation", "Computational",
    "Computational basic method", "Computational biology", "Computational biology/modeling", "Computational Fluid Dynamics", "Computational Intelligence",
    "Computational Mechanics", "Computational Modeling", "Computational Science", "Computational statistics", "Computer", "Computer Animation", "Computer Architecture",
    "Computer Architecture Distributed Systems", "Computer Engineering", "Computer Engineering and Data Science", "computer games", "Computer Graphics",
    "Computer Information Engineering", "computer interaction", "Computer Network", "Computer Networks", "Computer Networks Wireless Sensor Networks",
    "computer science", "Computer Security", "Computer Security Pattern Recognition Computer", "Computer Systems", "Computer Vision", "Computer-Assisted",
    "Computer-assisted Learning and Cognition", "Computer-mediated", "Computers", "Computing", "Computing Cloud", "Computing Computer", "Computing Deep Learning",
    "Computing Machine Learning", "Computing Network", "Concepts", "Conceptual", "Concrete", "Condition Monitoring", "Conduct", "Configurable", "Conflict",
    "Confocal Raman Spectroscopy", "Conjugate Gradient Methods", "Connected", "Connectivity", "Consent", "Conservation", "Construction", "Construction Governance",
    "Construction Governance Built Environment Construction", "Construction Industry", "construction materials", "Consultation", "Consumer", "Consumer Behavior",
    "Consumer Behavior Digital", "Consumer Behavior Digital Transformation Digital", "Consumer Behaviour", "Consumer Engagement", "Consumerism", "Consumers Behavior Leadership Digital Entrepreneurship",
    "Content", "Context", "Contrastive-learning", "Control", "Control and Instrumentation", "Control Engineering", "Control System", "Control Systems",
    "Control Systems Robotics Adaptive Fuzzy", "Control Theory", "ControlAutomation", "Controller", "Convergence", "Cooperative Business Management Rural Finance",
    "Coordination", "Corporate", "Corporate Governance", "Corporate Social Responsibility", "Correction", "Couples", "Course", "Courses", "Cover", "Coverage",
    "Covid", "CR-IoT", "Craftsmanship", "Creation", "Crises", "Critical", "CRM", "Crop", "Crops", "cross-border", "cross-cultural", "Cross-Cultural Communication",
    "Cross-section", "cross-sectional", "Crowdsourcing", "Cryptography", "Cryptology", "Crystals", "CSR", "Cultural", "Culture", "Curiosity-driven", "Curious",
    "Curriculum", "Customer", "Customer Experience", "Customer Experience Management", "Cutaneous", "Cyber", "Cyber Physical", "Cyber Physical System",
    "Cyber-physical system", "Cyber-physical systems", "Cyberbullying", "Cyberbullying Detection", "Cyberinfrastructure", "Cybersecurity", "Cybersecurity and Malware/Ransomware Analysis",
    "Cybersecurity Data", "Cybersecurity Malware/Ransomware Analysis", "Cybersecurity OT Security", "Cycles", "Data", "Data Analysis", "Data Analysis and Security",
    "data analytics", "data Blockchain", "Data governance", "Data Management", "Data Mining", "DATA PRIVACY", "Data Processing", "Data Retrieval", "Data Science",
    "Data Security", "Data Visualization", "data-driven", "data-driven decision making", "Database", "Database Data Mining", "database Edutainment Computer",
    "Database Management", "Databases", "Databases Data", "Databases Data Mining", "Datamining", "Dataset", "DDoS", "Decarbonization", "Decentralized", "Decision",
    "decision making", "Decision Science", "Decision Support", "Decision Support Systems", "Decision-making", "Deep", "Deep Learning", "Defense", "deformation of solid phase",
    "Degree", "Deployment", "Derivatives", "Dermatotoxicology", "Description", "Design", "Design Artificial Intelligent System", "Design Optimization", "Design/Implementation",
    "Designing", "Destination", "detail-oriented", "Detection", "Developmant", "Development", "Development Economics", "Development Economics Economic Growth", "DevelopmentCurious",
    "Devices", "Diagnosis", "Diagnostic", "Diagnostics", "Dielectric", "Dielectrics", "Differential", "Diffusion", "Digital", "Digital Business", "Digital communication",
    "digital design and manufacturing", "digital economy", "Digital Entrepreneurship", "Digital Forensics", "digital health", "Digital Image", "Digital Image Processing",
    "digital learning", "digital literacy", "Digital Marketing", "Digital Marketing Consumer Engagement Social", "digital pedagogy", "digital pedagogy innovation", "digital platforms",
    "Digital Signal Processing", "digital transformation", "Digital transformation Hospitality Management Psychology", "Digitalisasi", "Digitalization", "Digitally", "Direct",
    "Directors", "Disability", "Disaster", "Disaster Management", "Discipline", "Disciplined", "Disclosure", "Disease", "Diseases", "Disorders", "Display", "Distance",
    "Distance Learning", "Distributed", "Distributed Computing", "Distributed Systems", "Distribution", "Document Analysis Computer Vision Deep", "Documentation", "DOE",
    "Domain", "Dosimetry", "Dots", "DRA", "Drainage", "Drive", "Driven", "Drives", "Drones", "Drpunitha", "Drug", "Drug delivery", "Drug delivery Wound healing Biomaterials",
    "Ds", "Dual", "Dynamic", "Dynamical systems", "Dynamics", "E-Business", "E-Commerce", "E-Governance", "e-Health", "e-HRM", "E-learning", "e-Technology",
    "Early Childhood Education Digital Learning", "Earning", "Earnings", "Earth", "ECG", "ecg Signal", "ECG Signal Processing", "Eco-Friendly", "Ecological", "Ecology",
    "Ecommerce", "Econometric", "Econometrics", "Economic", "Economic Development", "Economic Growth", "Economics", "Economics Business", "Economics Digital Economy and Innovation",
    "Economics Economic", "Economics Economic Growth", "Economics Environmental", "Economics Finance", "Economics Human", "Economics Macroeconomics and Monetary Economics",
    "Economics of Innovation", "Economics of Innovation Industrial Development", "Economics/Applied", "Economy", "Ecophysiology", "Ecosystem", "Ecosystems", "Ecotourism",
    "Edge", "Edge and Fog computing", "Edge Computing", "Edtech", "Education", "education educational", "Education Educational Technology", "Education Technology",
    "Education Technology Image Processing Intelligent", "Educational", "Educational Data Mining", "Educational Psychology", "Educational Technology", "Edutainment Computer",
    "Effect", "Effectiveness", "Efficiency", "Efficient", "eHealth", "EHR", "Electric Vehicle", "Electric Vehicles", "Electrical", "Electrical and Electronics Engineering",
    "Electrical Electronics", "Electrical Electronics Engineering", "Electrical Engineering", "Electrocardiography", "Electrochemistry", "Electromagnetic", "Electromagnetics",
    "Electromagnetics Antennas and Propagation Electronics", "Electronic", "electronic engineering", "Electronic imaging applications", "Electronics", "Electronics and Communication",
    "Electronics and Communication Engineering", "Electrooptics", "Electrophysiology", "Elementary", "Elementary Education Research", "Embedded", "Embedded System Design Electronic System",
    "Embedded Systems", "Embodied AI", "Emergency", "Emergent", "Emerging", "emerging markets", "EmergingTech4Health Physical AI Machine Learning", "Empathetic", "Empathy",
    "Employee", "encompass power systems", "Encryption", "Energy", "Energy and Environment", "Energy and Fuels", "Energy and Fuels Aerospace Engineering", "Energy conversion",
    "Energy Economics", "Energy Economics Environmental Management", "Energy Efficiency", "Energy efficiency and Internet", "Energy Management", "Energy policy", "Energy Storage",
    "energy systems", "Energy Transition", "Energy Vehicles", "Energy-aware", "Energy-Efficient", "Energy-Powered", "Energy-X-nexus", "Engagement", "Engineering",
    "engineering design", "Engineering Embedded", "engineering management", "Engineering management Information Technology Engineering", "Engineering Mechanical Engineering",
    "Engineering RF Engineering Antenna Engineering", "EngineeringArtificial", "Engines", "Enhanced oil recovery", "Enhancement", "Enterprise", "enterprise architecture",
    "Enterprise Architecture Data Analytics Artificial", "Entrepreneurial", "entrepreneurial orientation", "Entrepreneurship", "Entrepreneurship Business", "Entrepreneurship Development",
    "Entrepreneurship Finance", "Entrepreneurship Innovation", "Entrepreneurship Innovation Intrapreneurship Leadership Strategic", "Entrepreneurship Social", "Entrepreneurship Sustainable Development",
    "Entrepreneurship/Social", "Envelopment", "Enviro", "Environment", "Environment Computer Vision", "Environment Optimal Control Sustainable Development", "Environmental",
    "environmental economics", "Environmental Impact and Risk Assessment", "Environmental Issues", "Environmental Landuse Planning", "Environmental Management", "Environmental Modeling",
    "environmental science", "Environmental sustainability", "Environments", "Epidemiology", "Eptesicus", "Equations", "Equitable", "Equity", "Ergonomics", "ESG",
    "Estimation", "Ethical", "ethical awareness", "ethical decision-making", "ethical leadership", "Ethics", "Ethnography", "Evaluation", "Evaluation/Real", "Event",
    "evidence-based", "Evolutionary", "Evolutionary computation", "Evolutionary computation Quantum computing Multiobjective", "Evolutionary Computing", "Example", "Exchange",
    "Execution", "Executive", "Exercise", "Exergy", "Experimental", "experimental design", "Experimentation", "Experiments and measurements", "Expert", "Expert System",
    "Expert Systems", "Expertise", "Explainability", "Explainable", "Exploration", "Extension", "Extraction", "Extreme Learning Machine Intelligent Diagnosis", "Eye",
    "Facility", "Family", "Farm", "Farming", "Fatigue", "Fault", "Fault Diagnostics", "Fault-tolerant", "FEA", "Feature Extraction", "Feature Selection", "Federated",
    "Feedback", "FEM", "Fermentation", "Ferroelastics", "ferroelectric-ferromagnetics", "Ferroelectricity", "fiber laser", "Fiber laser ipv6 Renewable energy",
    "Fibrillation", "Field", "Films", "Filtering", "Filters", "Finace", "Finance", "Finance Banking", "Finance Banking Information TEchnology", "Finance Human",
    "Finance Insurance Risk Management", "Finance Insurance Risk Management Big", "Financial", "Financial Literacy", "Financial Management", "financial market design",
    "Financial Reporting", "financial technology", "Finite Difference Formulation", "Finite Element Method", "FinTech", "Firm", "Fiscal", "Flight", "Flood", "Flow",
    "Fluids", "fMRI", "Focus", "Fog Computing", "Fog/Edge", "Food", "Foodborne", "Footprint", "Foreign", "forensicCyber", "Forensics", "Formation", "Formative",
    "Formulation", "Foundations", "FPGA", "Fractional", "Fractional-Order", "Fracture", "Framework", "Frameworks", "Freedom", "Frequency", "Freshwater", "FSO",
    "Functional", "Fundamentals", "Fusion", "Fuzzy", "Fuzzy Clinical Datasets", "Fuzzy logic", "Fuzzy PID Control", "Fuzzy Systems", "Fuzzy-Neural", "FVM/FDM",
    "Game", "Games", "Games Gamification", "GamesGamification", "Gamification", "GARCH", "Gas", "Gene Expression", "Gene Expression Analysis", "General", "Generation",
    "Generative", "Generative AI", "Genetic", "Genetics", "Genomics", "Genomics and Computational Biology", "GeoAI", "Geochemical", "Geoenergy", "Geographic",
    "Geographical", "Geography", "Geological", "Geology", "Geomechanics", "Geometry", "Geophysical", "Geoscience", "Geosciences", "Geospatial", "Geosynthetics",
    "Geotechnical", "Geotechnology", "GIS", "GIS and remote sensing", "GIS Remote Sensing", "GIS Remote Sensing Machine Learning", "GIS-Based", "Global", "Globalization",
    "Glycogen", "Glycosidic", "Gmail", "Governance", "Grants", "Graph", "Graph Theory", "Graphene", "Graphical", "Graphics", "Graphs", "Green", "Green 5G and 6G",
    "Green Finance", "Green Supply Chain", "Grid", "Grid computing", "Grid-connected", "Grids", "Ground", "Groundwater", "Groups", "Growth", "Guided", "Hacking",
    "Handling", "Hardware", "Hardworking", "Harvesting", "Hazard", "Hazards", "HCIS", "HCIS Services", "HCR", "Health", "Health communication", "Health Data",
    "Health Data Science", "Health economics", "Health Informatics", "Health Information", "health information systems", "Healthcare", "Healthcare 5 0", "Healthcare AI",
    "Healthcare Application Environment", "Healthcare Applications", "Healthcare Applications of AI", "Healthcare Modelling Machine learning Deep", "Healthcare quality",
    "healthcare quality improvement", "Healthcare Systems", "Healthcare Technologies", "Healths", "Heart", "Heat transfer", "Hedging", "Heterodox", "High", "high-dimensional",
    "high-frequency trading", "High-Performance", "high-temperature", "Higher", "History", "Holography RF and Microwave Engineering", "Homes", "Horticultural", "Hospitality",
    "Hospitality Management", "Host", "Hotel", "Housing", "HPC", "HR", "HRM", "HRM Organization Behavior Organization Commitment", "Humam", "Human", "Human Computer",
    "Human Computer Interaction", "Human Resource Management", "Human Resources", "Human Resources Management", "Human-centered", "Human-Centric", "Human-Computer",
    "Human-Computer Interaction", "Human-computer interaction and Multi modal", "human-Machine", "Human-Robot Interaction", "Humanoid", "HVAC", "Hybrid", "hybrid optimization",
    "Hybrid Optimization Techniques", "Hybrid PV system", "Hybrid PV system Modelling Machine", "Hydraulics", "Hydro-informatics", "Hydrodenitrogenation", "Hydrodynamics",
    "Hydrogeology", "Hydrological", "Hydrology", "Hydropower Reservoirs Soil Erosion Susceptibility", "Hygiene", "Hypersonic", "ICT Management Technology Policy Entrepreneurship",
    "Identification", "Identity", "Ideology", "Illness", "Image", "Image Analysis", "Image Analysis Disaster Communications Digital", "Image and video processing", "Image Processing",
    "Image/audio/video", "Image/Video", "Images", "Imaging", "Immersive", "Immunology", "impact assessment", "Impacts", "Implementation", "Implications", "Improvement",
    "Inclusion", "Inclusive", "Income", "Indexes", "Indoor", "Industrial", "Industrial Anthropology", "Industrial design", "Industrial Internet of Things", "Industrial organization",
    "Industry", "Industry 4", "Industry Circular Economy", "Inequality", "Inference", "Infocommunication", "INFORMATICS", "informatics Machine", "Information", "Information Analytics",
    "Information and communication", "Information and Communication Technology", "information asymmetry", "Information Engineering", "Information Management", "Information Security",
    "Information System", "Information Systems", "Information Technology", "Information Theory", "Information Theory Coding", "Informatization", "Informed", "Infrastructure",
    "Infromation", "Injury", "Innovation", "innovation management", "Innovations", "Innovative", "Innovative Behavior", "Inorganic", "Inquiry", "Insights", "Institutional",
    "Instructional Design", "Instrumentation", "Insurance Risk Management", "Integrated", "Integrated Water Resources Management IWRM", "Integration", "integration-centric",
    "Integrity", "INTELIGENCE", "Intellectual", "Intellience", "Intelligence", "Intelligence Applied Artificial Intelligence Machine", "Intelligence Digital Transformation",
    "Intelligence Manufacturing Systems", "Intelligence Wireless", "intelligence/ai", "IntelligenceSimulationNonlinear", "Intelligent", "Intelligent computing", "Intelligent computing Intelligent systems",
    "Intelligent Control", "Intelligent Education", "Intelligent Manufacturing", "Intelligent sensing", "Intelligent System", "Intelligent Systems", "Intelligent Transportation Systems",
    "Intelligent Tutoring", "Intelligent Tutoring Systems", "Interaction", "Interactions", "Interactive", "Intercultural", "Interdependence", "Interdisciplinary", "Interest",
    "Interface", "Interfaces", "Intergenerational", "Internal", "International", "international business", "International Economics", "International Economics and Finance",
    "International Finance", "Internet", "Internet of Everything", "Internet of Everything IoET", "Internet of Things", "Internet-of-Things", "Interorganizational",
    "Interpersonal", "Intervention", "Interventional", "Intraoperative", "Inventory", "Investment", "Investor", "IoMT", "IoT Big Data", "IoT Internet of Things", "IoT Machine Learning",
    "IOT Machine Learning Healthcare Application", "IoT Neural Networks", "IoT Neural Networks AI Healthcare", "IoT Security", "IoT Software Engineering",
    "IoT Software Engineering Augmented Reality/Virtual", "IoT-Based", "IoT-enabled", "IoT-enabled Smart Environments", "IoT/WoT", "IP", "IP-Technology Transfer", "Ipv6",
    "IR4", "IRBs", "Irrigation", "Irrigation Automation Water and Energy", "Irritation", "IS", "IS/IT", "Islamic", "Issues", "IT", "IT governance", "IT Infrastructure Security Management",
    "Its", "Java Programming C Visual C", "Job", "Justice", "Kerywords", "Keywpords", "Khalidharism", "Knowledge", "Knowledge Discovery", "Knowledge Discovery Knowledge Management Computational",
    "Knowledge Management", "Knowledge-Intensive", "KP", "Laboratory", "Labour/Population", "Land", "land use", "Language", "Language Models", "Large", "Large Language Models LLM",
    "Laser", "Law", "Layer", "Leadership", "Learner", "Learning", "learning analytics", "learning Bio-medical Signal/Image Processing", "Learning Bioinformatics", "Learning Cloud Computing",
    "Learning Deep Learning", "Learning Difficulty Analysis", "Learning Health", "Learning Metals Artificial Intelligence Mechanical", "Learning Signal", "Legal", "Libraries", "LiDAR",
    "Life", "Lifecycle", "lifelong learning", "Limnology", "Line", "Linear", "Linguistics", "Linkages", "Liquid", "Liquidity", "Literacy", "Literate", "Lithium-ion", "Litigation",
    "Livelihoods Microfinance Financial Inclusion Agribusiness", "Living", "Local-Global", "Localisation", "Location", "Logistics", "Low", "Low-Power", "M-Learning", "Machine",
    "Machine intelligence", "Machine Learning", "Machine Vision", "Machine-Learning", "Machine-to-machine", "MachineLearning", "Macroeconomic", "Macroeconomics", "Macroeconomics and Applied Econometrics",
    "Macroeconomics and Monetary Economics", "Magnetic Resonance Imaging", "Making", "Management", "Management and Entrepreneur Education", "Management Digital", "Management Entrepreneurship",
    "Management Hospitality", "Management in Agriculture Sensors", "Management Information", "Management Information Technology", "Management Islamic", "Management Marketing", "Management Organizational behavior",
    "Management Soil Erosion and Sediment", "Management Sustainable Rural Development", "Management Tourism Economics", "Management Water Quality Assessment", "Managerial", "MANET", "Manufacturing",
    "manufacturing systems", "Mapping", "Marine", "Market", "market structure", "Marketing", "Marketing Business", "Marketing Consumer", "Marketing Consumer Behaviour Customer Experience",
    "marketing Economic", "marketing management", "marketing production management", "Marketing Research", "Marketing26", "Markets", "mass transfer", "Massive", "Material", "Materials",
    "Materials science", "Mathematical", "Mathematical Modeling", "Mathematics", "Mathematics Education", "MATLAB Programming", "MATLAB Simulation", "Measurement", "Measurement RF Technologies Microwave Communication",
    "Measures", "Mechanical", "Mechanical Engineering", "Mechanical Properties", "Mechanics", "Mechanism", "Mechanisms", "Mechatronic", "Mechatronics", "Media", "Media Marketing Consumer Brand Relationship",
    "Media Marketing Theory Building", "Mediated", "Medical", "Medical Big Data", "Medical devices", "Medical Image", "Medical Image Analysis", "Medical Image Analysis Machine Learning", "Medical Images",
    "Medical Images Signal Processing", "Medical Images Signal Processing CyberSecurity", "Medical Imaging", "Medical Informatics", "Medical Informatics Biomedical Engineering Machine", "Medicine", "Medium Enterprises",
    "Memetic", "Mental", "Mentoring", "Mergers", "Mesh", "Meta-learning", "Metacognition", "Metaheuristic", "Metals", "Metamaterial", "Metamaterial/Metasurface", "Metamaterial/Metasurface Antennas",
    "Metaverse", "Methodologies", "Methodology", "Methods", "Metrology", "Mgt", "Micro Takaful", "MICROASSEMBLY", "Microbe", "Microbial", "Microbiology", "Microeconomic", "Microeconomics",
    "Microelectronics Embedded Systems Digital Systems", "Microgrid", "Microgrids", "MICROMANIPULATION", "Microstructure", "Microwave Circuit Design", "Microwave Communication", "Microwave Engineering",
    "Microwave Sensors", "Migration", "Milieux", "MIMO", "MIMO Antennas", "Mindset", "Mineralogy", "Mining", "Mitigation", "Mixed", "ML", "Mobil", "Mobile", "Mobile Ad Hoc Networks",
    "Mobile Ad Hoc Networks Machine", "Mobile Agents", "Mobile Agents Artificial Intelligence Mathematical", "Mobile Applications", "Mobile Cloud Computing", "Mobile Computing", "Mobile Edge Computing",
    "Mobile Learning", "Mobile learning Mooc Gamification Online", "mobile networks", "Mobile Networks Internet of Things", "Mobile Robots", "Mobile/Pervasive/Ambient/Ubiquitous", "Modal", "Model",
    "Model Predictive Control", "Modeling", "Modeling and Simulation", "Modeling Hydroinformatics GIS and Remote", "Modeling Modeling Data Mining", "Modeling Simulation", "Modelling", "modelling Simulation",
    "Models", "Molecular", "Molecular Dynamics", "Monitoring", "Monitoring Systems", "Monte Carlo", "MOOCs", "Motion", "motion recognition", "MPPT", "MR", "MRI", "MSMEs", "Multi", "Multi-agent",
    "Multi-Agent Systems", "multi-component", "Multi-input", "Multi-Modal", "Multi-output", "multi-robot", "Multi-Sensor", "Multiagent", "Multicriteria", "Multidisciplinary", "Multimedia",
    "multimedia database", "Multimedia Graphics NOC Data Analysis", "Multimedia Systems", "Multimodal", "Multimodal AI", "Multinational", "Multiphysics", "Multiple Criteria Decision Making",
    "Multiscale", "Multiuser", "multivariate analysis", "Musculoskeletal", "Musculoskeletal disorders", "Music", "Mutational", "My", "Nano", "Nanocomposites", "Nanomaterials",
    "Nanomaterials Thermal Energy Storage", "Nanomedicine", "Nanoparticles", "Nanophotonics", "Nanorobotics", "Nanotechnology", "Narrative", "Narratives", "Narrow", "Narrowband Internet of Things Wireless",
    "Natural", "Natural language", "Natural Language Processing", "Natural Resource Management", "Naval", "Navigation", "Navigation systems", "NDT", "Net", "Network", "Network Security",
    "Networked Control Systems", "Networking", "Networks", "Networks and Systems", "Networks Mobile", "Networks Software", "Networks-on-Chip Systems-on-Chip", "NetZero", "Neural", "Neural Networks",
    "Neuro-Fuzzy", "Neuro-imaging", "Neurodegenerative", "Neuroimaging", "Neurological", "Neuromarketing", "Neuroradiology", "Neurorehabilitation", "Neuroscience", "Neutrality", "Neutrosophic Sets Fuzzy Systems Decision",
    "New", "Noise", "Non-Destructive", "Non-Renewable", "Non-text", "Nonlinear", "Nonlinear control", "Nonlinear Equations", "Nonlinear Optimization", "Nonlinear Systems Vibration Analysis Model",
    "Nonprofit/For", "Nonprofit/Public", "NOVEL", "Nuclear", "Numerical", "Numerical Optimization", "Object detection", "Occupational", "Ocean", "Oceanography", "Ocular", "ODL", "Offshore",
    "Oil", "Omnichannel", "on Water Systems Hydropower Reservoir", "Oncological", "Oncology", "Online", "Online Learning", "Open", "Operating", "Operating system", "Operation", "Operation Management",
    "Operational", "Operations", "operations management", "Operations Research", "Operators", "Opportunity", "Optical", "Optical Networking LiFi", "Optics", "Optimal Control", "Optimisation",
    "Optimization", "Optimization Algorithms", "optimization techniques", "Optoelectronics", "Optomechatronics", "Orbital", "Organic", "Organisation", "Organization", "Organization Behavior Organization Commitment",
    "Organization Behavior Organization Commitment Innovative", "Organizational", "Organizational Behavior", "Organizational Culture", "Organizational development", "Organizational Performance",
    "Organizational Theory", "Organizations", "Orientation", "Orientations", "Other", "Paradigms", "Parallel", "Parallel computing", "Participant", "Partnerships", "Party", "Patent", "Pathogen",
    "Pathogens", "Pathology", "Pathology Entomology", "Patient", "patient engagement", "patient-centered", "Pattern Recognition", "Pedagogy", "Pediatric", "Peer-to-Peer", "Perception", "Performance",
    "Performance and Ubiquitous Computing", "Performance and Ubiquitous Computing Data", "performance measurement", "Performance/modelling/optimization", "Performing", "Personal Classification", "Pervasive",
    "Petroleum", "Pharmaceutical", "Pharmaceutics", "Pharmacokinetics", "phase change", "Phase change materials Nanofluids Heat", "Philanthropy", "Philosophy", "Photonic", "Photonics", "Photovoltaic",
    "Physical", "Physical Geography", "Physics", "Physiology", "PID Control Quadrotor Vehicle Platoon", "Piezoelectrics", "Planners", "Planning", "Plant", "Plant nutrition", "Plant-Soil", "Plant-Water",
    "Plants", "Plasticity", "Platforms", "Platforms and infrastructures", "Platoons", "Pocessing", "Polarized", "Policy", "Policynment", "Polishing", "Political", "Polymer", "Polymeric", "Polysaccharides",
    "Pooling", "Portfolio", "Pose", "Positive", "Postgraduate", "Poverty", "Power", "power amplifier", "Power Amplifiers", "power electronics", "Power System", "Power Systems", "Power-Aware", "Practice",
    "Practices", "Precision", "Precision Agriculture", "Preconception", "Prediction", "Predictions", "Predictive Analytics", "Predictive Control Neural Networks Mechanical", "Predictive Modeling", "Presence",
    "Preservation", "Preserving", "Prevention", "Preventive", "Pricing", "Principles", "Privacy", "Privacy Artificial Intelligence", "Private", "Proactive", "Probability", "Problem", "problem-solving",
    "Process", "Process Engineering", "Processes", "Processing", "ProcessingComputer", "Product", "product design", "product innovation", "product innovation design methods", "Production", "Productivity",
    "Professional", "Profit", "Program", "Programming", "Project", "Promoting", "Promotion", "Properties Information Technology", "Propulsion", "Protected", "Protection", "Protocol", "Protocols",
    "Provenance", "Prudential", "Psychiatry", "Psychological", "Psychology", "Public", "Public and Environmental Administration", "Public Health", "Public Policy", "Public Policy Analysis",
    "Public Policy Governance Sustainable Development", "Publishing", "Purchasing", "PV", "Pyroelectrics", "QoS", "Quadrotor", "Qualitative", "Quality", "Quality Management", "Quantitative",
    "Quantities", "Quantum", "Quantum Computing", "Quantum Machine Learning", "R&D", "R&D-driven", "Radar", "Radar Cross Section Reduction", "Radiation", "Radio", "Radiologists", "Radiology",
    "Radiomics", "Radiotherapy", "RCS", "Reaction", "reactive flows", "Real-Time", "Real-Time Embedded System", "Real-time optimization", "Real-Time Systems", "Reality", "Reasoning", "Recognition",
    "Recommendation", "Recommender", "Recommender SystemsMachine Learning", "Reconfigurable", "Reconfigurable Antennas", "Reconfigurable Antennas Microwave Sensors", "Reconstruction", "Record",
    "Records", "Recovery", "Reduction", "Reflective", "Reform", "Regional", "Regional Economics", "Regression", "Regulation", "Regulatory", "Rehabilitation", "Reinforced", "Reinforcement learning",
    "Related", "Relational Database", "Relational Database Data Mining", "Relational Databases", "Relational Databases Data Mining", "Relations", "Relationship", "Relationships", "Relevance", "Reliability",
    "Reliability Analysis", "Reliable", "Remote", "Remote Sensing", "Rendering", "Renewable", "Renewable Energy", "Rental", "Representation", "Research", "Research Administration", "research-driven",
    "Researcher", "Reservoir", "Reservoir engineering Reservoir", "Reservoir Management", "Residual", "Residual Stress", "Resilience", "Resilient", "Resistance", "Resonator", "Resource", "Resource Management",
    "Response", "Responsibility", "Responsible", "Restoration", "results-focused", "Retail", "Retailing", "Retrieval", "Review", "Revolution", "RF Engineering", "RF Technologies", "RFID", "Rhythm", "Rights",
    "RIS", "Risk", "Risk Analysis", "Risk Assessment", "Risk Management", "risk-taking", "Risk/reliability", "Robot", "Robotic", "Robotics", "Robotics Adaptive", "robotics and automation", "Robotics Control",
    "Robotics Control AI Architectural Engineering", "Robotics Multi-fingered Manipulation", "Robotics Signal Processing", "Robotics/Mobile", "Robots", "Robust", "Role", "ROS", "Routing", "Rural Development Cooperative Economics Rural",
    "Safety", "Sales", "Satellite", "Satisfaction", "Saving", "Scalable", "Scanning", "Scene", "Scheduling", "School", "Schools", "Science", "Science Clinical", "Science Computer", "Science Education",
    "Science Engineering", "Sciences", "Scientific", "scientific computing", "SCM", "SDN", "Search", "Searching", "Secondary", "Sector", "Secure", "Secure AI", "Secure Healthcare NeuroD", "Security",
    "Security and Cryptography", "Security Data", "Security Graph Theory", "Security Mobile", "Security Privacy", "Security Privacy Artificial Intelligence Machine", "security Quantum computing", "SecurityIoT",
    "Segmentation", "Self-evaluation", "Self-motivated", "Self-Organizing", "Semantic", "Semiconductor", "Sensing", "Sensing Applications Climate Change Impacts", "Sensor", "Sensor Network", "Sensor networks",
    "Sensor-Actor", "Sensor/LAN Networking", "Sensors", "Sensors Cloud", "Sensors in Agriculture", "Sensors uav Wireless networks", "Sentiment Analysis", "Sentiment analysise", "Serotinus", "Service",
    "Service-Oriented", "Services", "Sets", "Shariah", "Sharing", "Shift", "Ship", "Shopping", "Signal", "Signal Processing", "Signal Recovery", "Signal/Image Processing", "Signalling", "Signals",
    "Simulation", "Simulation Multiple Criteria Decision Making", "simulation-based", "Situated", "Skin", "Small", "small and medium enterprises", "Smart", "Smart Cities", "Smart City", "Smart devices",
    "Smart Grid", "Smart Health", "smart healthcare", "Smart Healthcare Systems", "Smart Systems", "Smart traffic Computational intelligence", "Smart-health", "SMEs", "SMEs Development", "Social",
    "Social Computing", "Social media", "Social Media Marketing", "Social Networking", "Social Responsibility", "Society", "Socioeconomic", "Socioemotional", "Sociology", "Soft", "Soft Computing",
    "Soft computing Artificial intelligence Optimization", "Soft Computing Machine Learning", "Software", "Software Development", "Software Engineering", "Software systems", "Software Testing",
    "Software-Defined Networking", "Software-Defined Networking SDN IPv6", "Software-Defined Networking SDN IPv6 Networks", "Soil", "Soil erosion", "Soil Moisture", "Soils", "Solar Energy",
    "Solar Energy Conversion Applications Nanomaterials", "Solid", "Solutions", "Solving", "Sonochemistry", "Sources", "Space", "Spacecraft", "Sparse Signal Recovery", "Spatial", "Spatial Information",
    "Special", "Species", "spectral methods", "Spectroscopic", "Spectroscopy", "Spectrum", "spectrum management", "Speech", "Speech Processing", "Spine", "Spirituality", "Sport", "Stability",
    "Stabilization", "Stainable", "Stakeholder", "Stakeholders", "Standardization", "Standards", "Starch", "Startup", "Startups", "State", "States", "Statistical", "statistical computing",
    "Statistical Learning", "Statistical Modeling", "Statistics", "Steel", "STEM", "Stewardship", "Stimulation", "Stochastic", "Stock", "Storage", "StorageAerospace", "Stormwater Management",
    "Strategic", "strategic management", "Strategic Marketing", "Strategies", "Strategy", "Stream", "Strength", "Stress", "Stresses", "Stroke", "Structural", "structural engineering", "Structural Health Monitoring",
    "Structures", "Student", "Student Performance Prediction", "student-centered learning", "Students", "Studies", "Study", "Subjects", "Succession", "Supercomputing", "Supercritical", "Supervised learning",
    "Supervision", "Supply Chain Management", "supply chains", "Support", "Support System Multiple-Criteria Group Decision", "Supported", "Surface", "Surface treatment", "Surgery", "SUSCOW", "Sustainability",
    "Sustainability Socioeconomic Impact Assessment Applied", "Sustainable", "Sustainable Agriculture", "Sustainable Computing", "Sustainable Computing Network Optimisation Smart", "Sustainable Development",
    "Sustainable Tourism", "Sustainable Water", "Swarm", "Swarming", "Symbiotic", "Symbolic", "Synaptic", "Synthesis", "Synthesizer", "System Modeling", "system modelling", "SystemMedical", "Systems",
    "Systems and control", "Systems Applications", "systems Data", "Systems Decision support", "systems design", "Systems Digital", "Systems Electrical Engineering", "systems Electrical Engineering Embedded Systems",
    "Systems Engineering", "Systems Fuzzy", "Systems Machine Learning", "Systems Nonlinear", "Systems Programming", "Systems Robotics", "Systems/Political", "Tagoreiet", "Takaful", "Task", "TCP", "TCP/IP",
    "Teacher", "Teaching", "Team", "Teamwork", "Technical", "Technolog", "Technological", "Technologies", "Technology", "technology adoption", "Technology Enhanced Learning and Collaborative", "Technology for Biomedical",
    "Technology Innovation", "Technology integration", "technology management", "Technology Management Strategic Management", "Technology Science", "technology-enhanced", "Telecardiology", "Telecommunication",
    "Telecommunications", "Telecoms", "Telehealth", "Telemedicine", "Temperature", "Temporal", "Terahertz", "TerrorismNetwork", "Testing", "Text Mining", "Theoretical", "Theories", "Theory", "Therapy",
    "Thermal", "Thermal Energy storage", "Thermal-Aware", "Thermoelasticity", "Thin", "Thin Film Polymeric Coatings", "Things", "Thinker", "Thinking", "Thoracic", "Through", "Time Series",
    "Time Series Analysis", "Tiny OS", "TinyOS", "Tissue", "Tolerant", "Tools", "Tools Educational Psychology Module Development", "Top-down", "Topic", "Total", "Tourism", "Tourism Economics",
    "Tourism Management", "Tourism Tourism", "Tourist Behavior", "Toxicological", "Toxicology", "Tracking", "Trade", "Trading", "Traffic", "Training", "Trajectory", "Transactions", "Transcriptomics",
    "Transfer Learning", "Transfer Thermal management Renewable Energy", "Transformation", "Transformational", "Transformer", "Transfromer", "Transgenerational", "Transition", "Translational", "Transmission",
    "Transparency", "Transport", "Transport Machine Learning in Hydrology", "Transportation", "Transportation Systems", "Travel", "Treatment", "Trends", "Trust", "Trustworthy", "Trustworthy AI", "Tunnel",
    "Turbulence", "TVET", "Twin", "Type-2", "UAV", "UAVs", "Ubiquitous", "Ubiquitous computing", "Ultrasound", "Uncertain", "Uncertainty", "Under", "Understanding", "Underwater", "Underwater Aquatic Communication",
    "Universal", "Unmanned Aerial", "Unsupervised learning", "Urban", "Urban Stormwater Management", "User", "UWSNsSustainable", "UX", "V2G Technology", "Value", "VANET Internet of Things Machine", "Variability",
    "Variant", "Vascular", "Vehicle", "Vehicle-to-Grid", "Vehicles", "Very", "Vibration", "Vibration Analysis", "Video", "Video Processing", "Virtual", "Virtual Reality", "Virtualization", "Vision",
    "Vision Mathematical Modelling Systems Programming", "Vision System", "Visual", "Visual Analytics", "Visual Computing", "Visualization", "VLM", "VLSI", "VLSI Design", "VLSI Design Nanoelectronics Machine Learning",
    "Vocational", "Volatility", "VR", "vSDN", "Vulnerability", "W2T", "Warfare", "Warming", "Wastewater and Solid Waste Management", "Water", "Water and energy management", "Water quality", "Water Quality Management Climate Change",
    "Water Resources", "Water Resources Management IWRM", "Water Resources Modeling Hydro-informatics Integrated", "Watermarking", "Watershed Management", "Wealth", "Wearable", "Wearable and Pervasive Systems",
    "Web", "Web Technology plants Climate change", "Web-Based", "Weighted", "Wellness", "Wildlife", "Wind", "Wired", "Wireless", "Wireless Ad Hoc Networks", "Wireless Communication", "Wireless Networks",
    "Wireless Sensor", "Wireless Sensor Networks", "WirelessCommunications", "Wisdom", "Without", "Women Empowerment", "Workers", "Workload", "Workplace", "World", "WSN", "WSNs/IoT", "WWW", "Zeolite",
]

DOMAIN_GROUP_ALIASES: dict[str, str] = {
    # AI & ML
    "ai": "AI/ML",
    "ai/ml": "AI/ML",
    "artificial intelligence": "Artificial Intelligence",
    "machine learning": "Machine Learning",
    "ml": "Machine Learning",
    "deep learning": "Deep Learning",
    "neural networks": "Neural Networks",
    "nlp": "Natural Language Processing",
    "computer vision": "Computer Vision",
    "nlp natural language processing": "Natural Language Processing",
    
    # Data & Analytics
    "data science": "Data Science",
    "data-science": "Data Science",
    "analytics": "Analytics",
    "big data": "Big Data",
    "data mining": "Data Mining",
    "data analysis": "Data Analysis",
    "business intelligence": "Business Intelligence",
    "bi": "Business Intelligence",
    "statistical": "Statistics",
    "statistics": "Statistics",
    "predictive analytics": "Predictive Analytics",
    "medical big data": "Medical Big Data",
    
    # Computer Science & Engineering
    "computer science": "Computer Science",
    "cs": "Computer Science",
    "software engineering": "Software Engineering",
    "software": "Software Engineering",
    "programming": "Programming",
    "web development": "Web",
    "cloud computing": "Cloud Computing",
    "database": "Database",
    "cybersecurity": "Cybersecurity",
    "security": "Security",
    "networking": "Networks",
    "network": "Networks",
    "wireless communications": "Wireless Communications",
    "wireless": "Wireless Communications",
    
    # Aerospace & Mechanical
    "aerospace": "Aerospace Engineering",
    "aerospace engineering": "Aerospace Engineering",
    "mechanical engineering": "Mechanical Engineering",
    "mechanical": "Mechanical Engineering",
    "robotics": "Robotics",
    "automation": "Automation",
    "control": "Control Systems",
    "control systems": "Control Systems",
    
    # Electrical & Electronics
    "electrical": "Electrical Engineering",
    "electrical engineering": "Electrical Engineering",
    "electronics": "Electronics",
    "power systems": "Power Systems",
    "energy": "Energy",
    "renewable energy": "Renewable Energy",
    "smart grid": "Smart Grid",
    
    # Agriculture & Environment
    "agriculture": "Agriculture",
    "agri": "Agriculture",
    "farming": "Agriculture",
    "environmental": "Environmental",
    "environment": "Environment",
    "climate": "Climate Change",
    "sustainability": "Sustainability",
    "sustainable": "Sustainability",
    
    # Healthcare & Medical
    "healthcare": "Healthcare",
    "health care": "Healthcare",
    "health": "Healthcare",
    "medical": "Medicine",
    "medicine": "Medicine",
    "biomedical": "Biomedical",
    "bioinformatics": "Bioinformatics",
    "health informatics": "Health Informatics",
    "telemedicine": "Telemedicine",
    "medical imaging": "Medical Imaging",
    "medical image processing": "Medical Image Processing",
    
    # Business & Economics
    "business": "Business",
    "finance": "Finance",
    "banking": "Banking",
    "economics": "Economics",
    "management": "Management",
    "marketing": "Marketing",
    "supply chain": "Supply Chain Management",
    "entrepreneurship": "Entrepreneurship",
    "innovation": "Innovation",
    
    # IoT & Edge Computing
    "iot": "Internet of Things",
    "internet of things": "Internet of Things",
    "edge computing": "Edge Computing",
    "fog computing": "Fog Computing",
    "sensor": "Sensors",
    "sensors": "Sensors",
    "wireless sensor networks": "Wireless Sensor Networks",
    "wsn": "Wireless Sensor Networks",
    
    # Blockchain & Crypto
    "blockchain": "Blockchain",
    "cryptocurrency": "Cryptocurrency",
    "web3": "Web3",
    "decentralized": "Decentralized",
    
    # 5G/6G Networks
    "5g": "5G",
    "6g": "6G",
    "5g/6g": "5G/6G",
    "communication": "Communications",
    "communications": "Communications",
    
    # Quantum Computing
    "quantum": "Quantum Computing",
    "quantum computing": "Quantum Computing",
    
    # Image & Signal Processing
    "image processing": "Image Processing",
    "signal processing": "Signal Processing",
    "computer vision": "Computer Vision",
    
    # Other
    "education": "Education",
    "learning": "Learning",
    "ar/vr": "AR/VR",
    "augmented reality": "Augmented Reality",
    "virtual reality": "Virtual Reality",
    "gaming": "Games",
    "entertainment": "Entertainment",
    "tourism": "Tourism",
    "logistics": "Logistics",
    "transportation": "Transportation",
    "civil": "Civil Engineering",
    "construction": "Construction",
    "geotechnical": "Geotechnical",
    "gis": "GIS",
    "remote sensing": "Remote Sensing",
    "photonics": "Photonics",
    "nanotechnology": "Nanotechnology",
    "materials science": "Materials science",
    "chemistry": "Chemistry",
    "physics": "Physics",
}

# Maps expected internal field -> list of acceptable header aliases (case-insensitive)
FIELD_ALIASES: dict[str, list[str]] = {
    "fullName": ["fullname", "full name", "name"],
    "email": ["email", "email address"],
    "university": ["university", "organization"],
    "universityLink": ["university link", "universitylink", "university url", "university website"],
    "website": ["website", "url"],
    "publisher": ["publisher"],
    "journalName": ["journal name", "journalname", "journal"],
    "journalSourceWebsite": [
        "journal source website",
        "journalsourcewebsite",
        "journal source",
        "journal website",
    ],
    "googleScholarLink": [
        "google scholar link",
        "googlescholarlink",
        "google scholar",
        "google scholar url",
    ],
    "country": ["country"],
    "state": ["state", "province"],
    "city": ["city"],
    "domain": ["domain", "sector"],
    "domain_group": ["domain_group", "domain group", "field category", "fieldcategory", "fieldCategory", "field_group", "domainGroup"],
    "industry": ["industry"],
    "designation": ["designation", "title", "job title"],
    "phone": ["phone", "phone number", "mobile"],
    "linkedin": ["linkedin", "linkedin url"],
    "citation": ["citation", "source citation", "reference"],
    "mailSource": ["mail source", "mailsource", "source", "email source"],
}

_FULL_NAME_PREFIX_PATTERN = re.compile(
    r"^(?:(?:dr|mr|mrs|ms|miss|mx|prof(?:essor)?|rev(?:erend)?|sir|dame)\.?\s+)+",
    flags=re.IGNORECASE,
)


def _normalize_full_name(value: str) -> str:
    """Remove common honorifics at the start of an uploaded full name."""
    return _FULL_NAME_PREFIX_PATTERN.sub("", value).strip()


def normalize_domain_group(raw_value: str | None) -> list[str]:
    """Normalize category-like values such as 'IT, Data Science' into canonical labels."""
    if raw_value is None:
        return []

    text = str(raw_value).strip()
    if not text:
        return []

    # Remove parentheses and brackets (they're just noise)
    text = re.sub(r"[\(\)\[\]\{\}]", " ", text)
    
    # Split on multiple types of separators: comma, semicolon, pipe, slash, colon, ampersand, "and", multiple spaces
    normalized_text = re.sub(r"\s*(?:,|;|/|\||\n|:|&|\band\b|\s{2,})\s*", "|", text, flags=re.IGNORECASE)
    normalized_text = re.sub(r"[-_]+", " ", normalized_text)
    chunks = [chunk.strip() for chunk in normalized_text.split("|") if chunk and chunk.strip()]

    canonical_lookup: dict[str, str] = {}
    for allowed in ALLOWED_DOMAIN_GROUPS:
        canonical_lookup[re.sub(r"\s+", " ", allowed.strip().lower())] = allowed
    for alias, canonical in DOMAIN_GROUP_ALIASES.items():
        canonical_lookup[re.sub(r"\s+", " ", alias.strip().lower())] = canonical

    result: list[str] = []
    seen: set[str] = set()

    for chunk in chunks:
        candidate = re.sub(r"\s+", " ", chunk).strip().lower()
        if not candidate:
            continue

        canonical = canonical_lookup.get(candidate)
        if canonical is not None:
            if canonical not in seen:
                result.append(canonical)
                seen.add(canonical)
            continue

        words = candidate.split()
        position = 0
        while position < len(words):
            match = None
            match_size = 0
            for size in range(len(words) - position, 0, -1):
                phrase = " ".join(words[position:position + size])
                if phrase in canonical_lookup:
                    match = canonical_lookup[phrase]
                    match_size = size
                    break

            if match and match not in seen:
                result.append(match)
                seen.add(match)
            position += match_size or 1

    return result


def _map_headers(columns: list[str]) -> dict[str, str]:
    """Return mapping of actual CSV column name -> normalized internal field name."""
    lookup: dict[str, str] = {}
    for field, aliases in FIELD_ALIASES.items():
        for alias in aliases:
            lookup[alias.lower().strip()] = field

    mapping: dict[str, str] = {}
    for col in columns:
        key = col.lower().strip()
        if key in lookup:
            mapping[col] = lookup[key]
    return mapping


def parse_file_bytes(file_bytes: bytes, filename: str) -> pd.DataFrame:
    try:
        if filename.lower().endswith((".xlsx", ".xls")):
            df = pd.read_excel(io.BytesIO(file_bytes), dtype=str, keep_default_na=False)
        else:
            df = pd.read_csv(io.BytesIO(file_bytes), dtype=str, keep_default_na=False)
    except Exception as exc:  # noqa: BLE001
        raise ValueError(f"Unable to parse file: {exc}") from exc

    header_map = _map_headers(list(df.columns))
    if "email" not in header_map.values():
        raise ValueError(f"File must contain an 'email' column. Found columns: {list(df.columns)}")

    df = df.rename(columns=header_map)
    # Keep only recognized columns
    keep_cols = [c for c in FIELD_ALIASES.keys() if c in df.columns]
    df = df[keep_cols]
    return df


def validate_and_clean_rows(df: pd.DataFrame) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """
    Returns (valid_rows, invalid_rows).
    Each valid row is a dict ready for duplicate checking / insertion.
    """
    valid_rows: list[dict[str, Any]] = []
    invalid_rows: list[dict[str, Any]] = []

    for _, row in df.iterrows():
        raw_email = str(row.get("email", "")).strip()
        record = {field: (str(row[field]).strip() if field in df.columns else "") for field in FIELD_ALIASES}
        record["fullName"] = _normalize_full_name(record["fullName"])

        raw_domain_group = (
            record.get("domain_group")
            or row.get("domain_group")
            or row.get("fieldCategory")
            or row.get("fieldcategory")
            or row.get("domainGroup")
            or ""
        )
        if raw_domain_group == "" and "domain" in row and str(row.get("domain", "")).strip() and "fieldCategory" not in df.columns and "fieldcategory" not in df.columns and "domainGroup" not in df.columns:
            raw_domain_group = str(row.get("domain", "")).strip()
        record["domain_group"] = normalize_domain_group(raw_domain_group)
        record["domain"] = map_domain(record.get("domain"))

        email_values = [email.strip() for email in raw_email.split(",") if email.strip()]
        if not email_values:
            record["email"] = raw_email
            invalid_rows.append(record)
            continue

        for email_value in email_values:
            email_record = record.copy()
            email_record["email"] = email_value
            if not is_valid_email(email_value):
                invalid_rows.append(email_record)
                continue

            email_record["email"] = normalize_email(email_value)
            valid_rows.append(email_record)

    return valid_rows, invalid_rows
